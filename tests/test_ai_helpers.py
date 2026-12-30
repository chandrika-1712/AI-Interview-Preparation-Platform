import json
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests

from ai_helpers import (
    make_next_question,
    make_questions,
    normalise_result,
    score_interview,
)
from avatar import (
    MAX_AGENT_SESSION_LENGTH_MINUTES,
    create_interviewer,
    fetch_messages,
    get_conversation_text,
    get_minutes_left,
)
from utils import (
    INTERVIEW_DURATION_MINUTES,
    MAX_INTERVIEW_QUESTIONS,
    MissingAPIKeyError,
    MIN_INTERVIEW_QUESTIONS,
    get_key,
)


def groq_response(content):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


class InterviewQuestionTests(unittest.TestCase):
    def test_question_plan_contains_ten_distinct_slots(self):
        questions = [f"Question {index}?" for index in range(MIN_INTERVIEW_QUESTIONS)]
        client = Mock()
        client.chat.completions.create.return_value = groq_response(
            json.dumps({"questions": questions})
        )

        with patch("ai_helpers.get_key", return_value="test-key"), patch(
            "ai_helpers.Groq", return_value=client
        ):
            result = make_questions("Software Engineer", "Built a service.")

        self.assertEqual(len(result), MIN_INTERVIEW_QUESTIONS)
        self.assertEqual(result[0], questions[0])

    def test_next_question_uses_conversation_and_avoids_existing_questions(self):
        plan = ["Explain your API design?", "How did you test it?"]
        client = Mock()
        client.chat.completions.create.return_value = groq_response(
            json.dumps(
                {
                    "question": "What trade-off did you consider for that API?",
                    "finished": False,
                }
            )
        )

        with patch("ai_helpers.get_key", return_value="test-key"), patch(
            "ai_helpers.Groq", return_value=client
        ):
            question = make_next_question(
                "Backend Engineer",
                "Built a REST API.",
                plan,
                "Question 1: Explain your API design?\nAnswer 1: I used REST.",
                [plan[0]],
            )

        self.assertIn("trade-off", question)
        sent_messages = client.chat.completions.create.call_args.kwargs["messages"]
        self.assertIn("I used REST.", sent_messages[1]["content"])
        self.assertIn(plan[0], sent_messages[1]["content"])

    def test_early_completion_uses_an_unasked_planned_question(self):
        plan = ["Explain your API design?", "How did you test it?"]
        client = Mock()
        client.chat.completions.create.return_value = groq_response(
            json.dumps({"question": "", "finished": True})
        )

        with patch("ai_helpers.get_key", return_value="test-key"), patch(
            "ai_helpers.Groq", return_value=client
        ):
            question = make_next_question(
                "Backend Engineer",
                "Built a REST API.",
                plan,
                "Question 1: Explain your API design?\nAnswer 1: REST.",
                [plan[0]],
            )

        self.assertEqual(question, plan[1])

    def test_completion_signal_is_accepted_only_after_ten_questions(self):
        asked = [f"Question {index}?" for index in range(MIN_INTERVIEW_QUESTIONS)]
        client = Mock()
        client.chat.completions.create.return_value = groq_response(
            json.dumps({"question": "", "finished": True})
        )

        with patch("ai_helpers.get_key", return_value="test-key"), patch(
            "ai_helpers.Groq", return_value=client
        ):
            question = make_next_question(
                "Backend Engineer",
                "Built a REST API.",
                asked,
                "Candidate discussed the role and project.",
                asked,
            )

        self.assertIsNone(question)

    def test_empty_next_question_response_is_retried_and_reported(self):
        client = Mock()
        client.chat.completions.create.side_effect = [
            groq_response(None),
            groq_response(None),
        ]

        with patch("ai_helpers.get_key", return_value="test-key"), patch(
            "ai_helpers.Groq", return_value=client
        ):
            with self.assertRaisesRegex(Exception, "could not write the next"):
                make_next_question(
                    "Backend Engineer",
                    "Built a REST API.",
                    ["Explain your API design?"],
                    "Candidate: I used REST.",
                    ["Explain your API design?"],
                )

        self.assertEqual(client.chat.completions.create.call_count, 2)


class AvatarInterviewTests(unittest.TestCase):
    def test_missing_provider_key_raises_a_typed_error(self):
        with patch("utils.os.getenv", return_value=None):
            with self.assertRaises(MissingAPIKeyError):
                get_key("UNCONFIGURED_TEST_KEY")

    def test_invalid_usage_response_is_treated_as_unknown_balance(self):
        response = Mock(status_code=200)
        response.json.return_value = []

        with patch("avatar.request_headers", return_value={}), patch(
            "avatar.requests.get", return_value=response
        ):
            self.assertIsNone(get_minutes_left())

    def test_avatar_prompt_and_session_allow_the_full_interview(self):
        response = Mock(status_code=201)
        response.json.return_value = {"id": "agent-id"}

        with patch("avatar.request_headers", return_value={}), patch(
            "avatar.requests.post", return_value=response
        ) as post:
            agent_id = create_interviewer(
                "Candidate",
                "Software Engineer",
                [f"Question {index}?" for index in range(MIN_INTERVIEW_QUESTIONS)],
            )

        self.assertEqual(agent_id, "agent-id")
        body = post.call_args.kwargs["json"]
        self.assertEqual(
            body["max_session_length_minutes"], MAX_AGENT_SESSION_LENGTH_MINUTES
        )
        self.assertIn(f"at least {MIN_INTERVIEW_QUESTIONS} questions", body["system_prompt"])
        self.assertIn(f"{MAX_INTERVIEW_QUESTIONS} questions total", body["system_prompt"])

    def test_avatar_network_failure_has_user_message_and_keeps_cause(self):
        with patch("avatar.request_headers", return_value={}), patch(
            "avatar.requests.post", side_effect=requests.Timeout("provider timeout")
        ):
            with self.assertRaisesRegex(
                RuntimeError, "video interviewer could not start"
            ) as error:
                create_interviewer("Candidate", "Engineer", ["Question?"])

        self.assertIsInstance(error.exception.__cause__, requests.Timeout)

    def test_avatar_session_uses_provider_maximum_without_local_timeout(self):
        self.assertEqual(MAX_AGENT_SESSION_LENGTH_MINUTES, 90)

    def test_empty_avatar_response_raises_a_user_facing_error(self):
        response = Mock(status_code=201)
        response.json.side_effect = ValueError("empty response")

        with patch("avatar.request_headers", return_value={}), patch(
            "avatar.requests.post", return_value=response
        ):
            with self.assertRaisesRegex(Exception, "video interviewer could not start"):
                create_interviewer("Candidate", "Engineer", ["Question?"])

    def test_avatar_transcript_without_candidate_messages_is_returned(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "data": [
                {
                    "id": "conversation-id",
                    "agent_id": "agent-id",
                    "status": {"started_at": "2026-12-30T10:00:00Z"},
                }
            ]
        }

        with patch("avatar.request_headers", return_value={}), patch(
            "avatar.requests.get", return_value=response
        ) as get, patch(
            "avatar.fetch_messages",
            return_value=[
                {"sender": "ai", "message": "What system did you build?"}
            ],
        ), patch("avatar.time.sleep"):
            transcript = get_conversation_text("agent-id")

        self.assertEqual(transcript, "Interviewer: What system did you build?")
        self.assertEqual(
            get.call_args.args[0], "https://api.bey.dev/v1/conversations?limit=50"
        )

    def test_missing_avatar_conversation_returns_empty_transcript(self):
        response = Mock(status_code=200)
        response.json.return_value = {"data": [], "has_more": False}

        with patch("avatar.request_headers", return_value={}), patch(
            "avatar.requests.get", return_value=response
        ), patch("avatar.time.sleep"):
            transcript = get_conversation_text("agent-with-no-call")

        self.assertEqual(transcript, "")

    def test_transcript_waits_for_completed_conversation_after_stop(self):
        ongoing_response = Mock(status_code=200)
        ongoing_response.json.return_value = {
            "data": [
                {
                    "id": "conversation-id",
                    "agent_id": "agent-id",
                    "status": {
                        "type": "ongoing",
                        "started_at": "2026-12-30T10:00:00Z",
                    },
                }
            ]
        }
        completed_response = Mock(status_code=200)
        completed_response.json.return_value = {
            "data": [
                {
                    "id": "conversation-id",
                    "agent_id": "agent-id",
                    "status": {
                        "type": "completed",
                        "started_at": "2026-12-30T10:00:00Z",
                        "ended_at": "2026-12-30T10:03:00Z",
                    },
                }
            ]
        }

        with patch("avatar.request_headers", return_value={}), patch(
            "avatar.requests.get",
            side_effect=[ongoing_response, completed_response],
        ), patch(
            "avatar.fetch_messages",
            side_effect=[
                [{"sender": "ai", "message": "What system did you build?"}],
                [
                    {"sender": "ai", "message": "What system did you build?"},
                    {"sender": "user", "message": "I built a REST API."},
                ],
            ],
        ), patch("avatar.time.sleep"):
            transcript = get_conversation_text("agent-id")

        self.assertIn("Candidate: I built a REST API.", transcript)

    def test_fetch_messages_uses_managed_conversation_endpoint(self):
        response = Mock(status_code=200)
        response.json.return_value = [
            {"sender": "ai", "message": "What did you build?"},
            {"sender": "user", "message": "A REST API."},
        ]

        with patch("avatar.request_headers", return_value={}), patch(
            "avatar.requests.get", return_value=response
        ) as get:
            messages = fetch_messages("conversation-id")

        self.assertEqual(len(messages), 2)
        self.assertEqual(
            get.call_args.args[0],
            "https://api.bey.dev/v1/conversations/conversation-id/messages",
        )


class InterviewScoringTests(unittest.TestCase):
    def test_scoring_request_uses_only_answered_pairs(self):
        questions = ["Technical question?", "Unanswered follow-up?"]
        answered_pairs = [
            {"question": questions[0], "answer": "A correct technical answer."}
        ]
        response_data = {
            "answers": [
                {
                    "question": questions[0],
                    "score": 8,
                    "summary": "Correct and clear.",
                    "strengths": ["Explained the approach"],
                    "improvements": ["Mention a trade-off"],
                    "detailed_feedback": "Relevant and accurate.",
                }
            ],
            "category_scores": {
                "technical_knowledge": 80,
                "accuracy": 85,
                "communication": 75,
                "problem_solving": 70,
                "relevance": 90,
            },
            "strengths": ["Clear explanation"],
            "areas_for_improvement": ["Discuss trade-offs"],
            "detailed_feedback": "The provided answer was relevant.",
            "final_summary": "Good partial response.",
            "resume_fit_percent": 75,
            "missing_skills": ["Testing", "Deployment", "Design"],
            "project_idea": "Build an API with integration tests.",
        }
        client = Mock()
        client.chat.completions.create.return_value = groq_response(
            json.dumps(response_data)
        )

        with patch("ai_helpers.get_key", return_value="test-key"), patch(
            "ai_helpers.Groq", return_value=client
        ):
            result = score_interview(
                "Backend Engineer",
                "Built a service.",
                questions,
                answered_pairs,
            )

        self.assertEqual(result["questions_asked"], 2)
        self.assertEqual(result["questions_answered"], 1)
        self.assertEqual(result["questions_unanswered"], 1)
        self.assertEqual(result["overall_score"], 80)
        prompt = client.chat.completions.create.call_args.kwargs["messages"][1]["content"]
        self.assertIn("A correct technical answer.", prompt)
        self.assertIn("Unanswered follow-up?", prompt)
        self.assertIn("score only these", prompt)

    def test_score_normalization_ignores_unanswered_questions(self):
        questions = [f"Question {index}?" for index in range(15)]
        answered_pairs = [
            {"question": question, "answer": f"Answer for {question}"}
            for question in questions[:5]
        ]
        raw_result = {
            "answers": [
                {
                    "question": pair["question"],
                    "score": 8,
                    "summary": "Clear.",
                    "strengths": ["Specific example"],
                    "improvements": ["Add an outcome"],
                    "detailed_feedback": "Relevant and clearly explained.",
                }
                for pair in answered_pairs
            ],
            "category_scores": {
                "technical_knowledge": 80,
                "accuracy": 85,
                "communication": 75,
                "problem_solving": 70,
                "relevance": 90,
            },
            "strengths": ["Clear examples"],
            "areas_for_improvement": ["Add measurable outcomes"],
            "detailed_feedback": "Good answers with room for more detail.",
            "final_summary": "A capable performance.",
            "resume_fit_percent": 75,
            "missing_skills": ["Testing", "Deployment", "Design"],
            "project_idea": "Build a small service with automated tests.",
        }

        result = normalise_result(raw_result, questions, answered_pairs)

        self.assertEqual(len(result["answers"]), 5)
        self.assertEqual(result["interview_score"], 80)
        self.assertEqual(result["questions_asked"], 15)
        self.assertEqual(result["questions_answered"], 5)
        self.assertEqual(result["questions_unanswered"], 10)
        self.assertFalse(result["insufficient_data"])

    def test_no_answer_returns_insufficient_data_without_calling_groq(self):
        with patch("ai_helpers.Groq") as groq:
            result = score_interview(
                "Engineer",
                "Resume text",
                ["Question 1?", "Question 2?"],
                [],
            )

        groq.assert_not_called()
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["questions_answered"], 0)
        self.assertEqual(result["questions_unanswered"], 2)
        self.assertTrue(result["insufficient_data"])


class TextInterviewFlowTests(unittest.TestCase):
    def test_manual_text_finish_scores_five_answered_questions(self):
        from pathlib import Path

        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.query_params["view"] = "interview"
        app.query_params["demo"] = "1"
        app.session_state["step"] = "text"
        app.session_state["name"] = "Candidate"
        app.session_state["role"] = "Backend Engineer"
        app.session_state["resume_text"] = "Built a REST API."
        app.session_state["question_plan"] = [
            f"Planned question {index}?" for index in range(MIN_INTERVIEW_QUESTIONS)
        ]
        app.session_state["questions"] = [app.session_state["question_plan"][0]]
        app.session_state["answers"] = []
        app.session_state["current_question"] = app.session_state["question_plan"][0]
        app.session_state["question_generation_error"] = None
        app.session_state["interview_started_at"] = time.time()
        app.session_state["mode"] = "text"
        next_questions = [
            f"Follow-up question {index}?" for index in range(2, 7)
        ]
        score_result = {
            "answers": [],
            "overall_score": 70,
            "interview_score": 70,
            "category_scores": {},
            "questions_asked": 6,
            "questions_answered": 5,
            "questions_unanswered": 1,
            "strengths": [],
            "areas_for_improvement": [],
            "detailed_feedback": "Five responses were evaluated.",
            "final_summary": "Partial interview evaluation.",
            "insufficient_data": False,
            "resume_fit_percent": None,
            "missing_skills": [],
            "project_idea": "",
        }

        with patch("avatar.get_minutes_left", return_value=15), patch(
            "ai_helpers.make_next_question", side_effect=next_questions
        ), patch("ai_helpers.score_interview", return_value=score_result) as scorer:
            app.run()
            for index in range(5):
                app.text_area[0].set_value(f"Answer {index + 1}").run()
                app.button[0].click().run()
            app.button[1].click().run()

        self.assertEqual(app.session_state["step"], "scorecard")
        self.assertEqual(len(scorer.call_args.args[2]), 6)
        self.assertEqual(len(scorer.call_args.args[3]), 5)
        self.assertEqual(len(app.session_state["answers"]), 5)

    def test_text_interview_scores_after_fifteen_questions(self):
        from pathlib import Path

        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.query_params["view"] = "interview"
        app.query_params["demo"] = "1"
        app.session_state["step"] = "text"
        app.session_state["name"] = "Candidate"
        app.session_state["role"] = "Backend Engineer"
        app.session_state["resume_text"] = "Built a REST API."
        app.session_state["question_plan"] = [
            f"Planned question {index}?" for index in range(MIN_INTERVIEW_QUESTIONS)
        ]
        app.session_state["questions"] = [app.session_state["question_plan"][0]]
        app.session_state["answers"] = []
        app.session_state["current_question"] = app.session_state["question_plan"][0]
        app.session_state["question_generation_error"] = None
        app.session_state["interview_started_at"] = time.time()
        app.session_state["mode"] = "text"
        next_questions = [
            f"Adaptive question {index}?" for index in range(1, MAX_INTERVIEW_QUESTIONS)
        ]
        score_result = {
            "answers": [],
            "overall_score": 70,
            "category_scores": {},
            "questions_asked": MAX_INTERVIEW_QUESTIONS,
            "questions_answered": MAX_INTERVIEW_QUESTIONS,
            "questions_unanswered": 0,
            "strengths": [],
            "areas_for_improvement": [],
            "detailed_feedback": "All answers were evaluated.",
            "final_summary": "Complete interview evaluation.",
            "insufficient_data": False,
            "resume_fit_percent": 70,
            "missing_skills": ["Testing", "Deployment", "Design"],
            "project_idea": "Build an API.",
            "interview_score": 70,
        }

        with patch("avatar.get_minutes_left", return_value=15), patch(
            "ai_helpers.make_next_question", side_effect=next_questions
        ), patch("ai_helpers.score_interview", return_value=score_result) as scorer:
            app.run()
            for index in range(MAX_INTERVIEW_QUESTIONS):
                app.text_area[0].set_value(f"Answer {index + 1}").run()
                app.button[0].click().run()

        self.assertEqual(app.session_state["step"], "scorecard")
        self.assertEqual(len(app.session_state["questions"]), MAX_INTERVIEW_QUESTIONS)
        self.assertEqual(len(app.session_state["answers"]), MAX_INTERVIEW_QUESTIONS)
        self.assertEqual(len(scorer.call_args.args[2]), MAX_INTERVIEW_QUESTIONS)
        self.assertEqual(len(scorer.call_args.args[3]), MAX_INTERVIEW_QUESTIONS)

    def test_expired_text_interview_moves_to_scoring(self):
        from pathlib import Path

        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.query_params["view"] = "interview"
        app.query_params["demo"] = "1"
        app.session_state["step"] = "text"
        app.session_state["name"] = "Candidate"
        app.session_state["role"] = "Backend Engineer"
        app.session_state["resume_text"] = "Built a REST API."
        app.session_state["question_plan"] = [
            f"Planned question {index}?" for index in range(MIN_INTERVIEW_QUESTIONS)
        ]
        app.session_state["questions"] = [
            "Question 1?",
            "Question 2?",
            "Question 3?",
            "Question 4?",
        ]
        app.session_state["answers"] = [
            "Answer 1.",
            "Answer 2.",
            "Answer 3.",
        ]
        app.session_state["current_question"] = "Question 4?"
        app.session_state["interview_started_at"] = (
            time.time() - INTERVIEW_DURATION_MINUTES * 60 - 1
        )
        app.session_state["mode"] = "text"
        score_result = {
            "answers": [],
            "overall_score": 70,
            "category_scores": {},
            "questions_asked": 4,
            "questions_answered": 3,
            "questions_unanswered": 1,
            "strengths": [],
            "areas_for_improvement": [],
            "detailed_feedback": "Three submitted answers were evaluated.",
            "final_summary": "Partial interview evaluation.",
            "insufficient_data": False,
            "resume_fit_percent": 70,
            "missing_skills": ["Testing", "Deployment", "Design"],
            "project_idea": "Build an API.",
            "interview_score": 70,
        }

        with patch("ai_helpers.score_interview", return_value=score_result) as scorer:
            app.run()

        self.assertEqual(app.session_state["step"], "scorecard")
        self.assertEqual(len(scorer.call_args.args[2]), 4)
        self.assertEqual(len(scorer.call_args.args[3]), 3)

    def test_manual_finish_without_an_answer_shows_insufficient_data(self):
        from pathlib import Path

        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.query_params["view"] = "interview"
        app.query_params["demo"] = "1"
        app.session_state["step"] = "text"
        app.session_state["name"] = "Candidate"
        app.session_state["role"] = "Backend Engineer"
        app.session_state["resume_text"] = "Built a REST API."
        app.session_state["question_plan"] = [
            f"Planned question {index}?" for index in range(MIN_INTERVIEW_QUESTIONS)
        ]
        app.session_state["questions"] = ["Question 1?"]
        app.session_state["answers"] = []
        app.session_state["current_question"] = "Question 1?"
        app.session_state["question_generation_error"] = None
        app.session_state["interview_started_at"] = time.time()
        app.session_state["mode"] = "text"

        app.run()
        app.button[1].click().run()

        result = app.session_state["result"]
        self.assertEqual(app.session_state["step"], "scorecard")
        self.assertTrue(result["insufficient_data"])
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["questions_asked"], 1)
        self.assertEqual(result["questions_unanswered"], 1)


class VideoInterviewFlowTests(unittest.TestCase):
    def test_video_can_start_with_twelve_free_minutes(self):
        from pathlib import Path

        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.query_params["view"] = "interview"
        app.query_params["demo"] = "1"
        app.session_state["step"] = "choose"
        app.session_state["chat"] = []
        app.session_state["minutes_left"] = 12
        app.session_state["name"] = "Candidate"
        app.session_state["role"] = "Backend Engineer"
        app.session_state["question_plan"] = [
            f"Question {index}?" for index in range(MIN_INTERVIEW_QUESTIONS)
        ]
        app.session_state["questions"] = list(app.session_state["question_plan"])
        app.session_state["answers"] = []

        with patch("avatar.create_interviewer", return_value="agent-id") as create:
            app.run()
            start_button = next(
                button for button in app.button if button.label == "Start video interview"
            )
            self.assertFalse(start_button.disabled)
            start_button.click().run()

        self.assertEqual(app.session_state["step"], "video")
        create.assert_called_once()

    def test_video_elapsed_timer_does_not_end_the_interview(self):
        from pathlib import Path

        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.query_params["view"] = "interview"
        app.query_params["demo"] = "1"
        app.session_state["step"] = "video"
        app.session_state["mode"] = "video"
        app.session_state["name"] = "Candidate"
        app.session_state["agent_id"] = "agent-id"
        app.session_state["interview_started_at"] = (
            time.time() - INTERVIEW_DURATION_MINUTES * 60 - 1
        )

        app.run()

        self.assertEqual(app.session_state["step"], "video")

    def test_stop_button_disconnects_then_scores_the_partial_transcript_once(self):
        from pathlib import Path

        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.query_params["view"] = "interview"
        app.query_params["demo"] = "1"
        app.session_state["step"] = "video"
        app.session_state["mode"] = "video"
        app.session_state["name"] = "Candidate"
        app.session_state["role"] = "Backend Engineer"
        app.session_state["resume_text"] = "Built a REST API."
        app.session_state["agent_id"] = "agent-id"
        app.session_state["interview_started_at"] = time.time()
        transcript = (
            "Interviewer: What system did you build?\n"
            "Candidate: I built a REST API."
        )
        score_result = {
            "answers": [],
            "overall_score": 75,
            "interview_score": 75,
            "category_scores": {},
            "questions_asked": 1,
            "questions_answered": 1,
            "questions_unanswered": 0,
            "strengths": [],
            "areas_for_improvement": [],
            "detailed_feedback": "One response was evaluated.",
            "final_summary": "Partial interview evaluation.",
            "insufficient_data": False,
            "resume_fit_percent": 70,
            "missing_skills": [],
            "project_idea": "",
        }

        with patch(
            "avatar.get_conversation_text", return_value=transcript
        ), patch("ai_helpers.score_interview", return_value=score_result) as scorer:
            app.run()
            stop_button = next(
                button for button in app.button if button.label == "Stop Interview"
            )
            stop_button.click().run()
            self.assertEqual(app.session_state["step"], "video_stopping")

            app.session_state["video_stop_requested_at"] = time.time() - 3
            app.run()
            app.run()

        self.assertEqual(app.session_state["step"], "scorecard")
        self.assertEqual(len(scorer.call_args.args[3]), 1)
        scorer.assert_called_once()

    def test_manual_video_finish_scores_all_responses_without_ten_question_gate(self):
        from pathlib import Path

        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.query_params["view"] = "interview"
        app.query_params["demo"] = "1"
        app.session_state["step"] = "scoring"
        app.session_state["mode"] = "video"
        app.session_state["name"] = "Candidate"
        app.session_state["role"] = "Backend Engineer"
        app.session_state["resume_text"] = "Built a REST API."
        app.session_state["agent_id"] = "agent-id"
        app.session_state["interview_started_at"] = time.time()
        transcript = "\n".join(
            [
                "Interviewer: What system did you build?",
                "Candidate: A REST API.",
                "Interviewer: How did you test it?",
                "Candidate: I added integration tests.",
                "Interviewer: What trade-off did you consider?",
                "Candidate: I chose consistency over write speed.",
            ]
        )
        score_result = {
            "answers": [],
            "overall_score": 75,
            "interview_score": 75,
            "category_scores": {},
            "questions_asked": 3,
            "questions_answered": 3,
            "questions_unanswered": 0,
            "strengths": [],
            "areas_for_improvement": [],
            "detailed_feedback": "Three responses were evaluated.",
            "final_summary": "Partial interview evaluation.",
            "insufficient_data": False,
            "resume_fit_percent": 70,
            "missing_skills": [],
            "project_idea": "",
        }

        with patch(
            "avatar.get_conversation_text", return_value=transcript
        ), patch("ai_helpers.score_interview", return_value=score_result) as scorer:
            app.run()

        self.assertEqual(app.session_state["step"], "scorecard")
        self.assertEqual(len(scorer.call_args.args[2]), 3)
        self.assertEqual(len(scorer.call_args.args[3]), 3)
        self.assertEqual(
            scorer.call_args.args[3][1]["answer"], "I added integration tests."
        )

    def test_video_with_questions_but_no_answers_gets_insufficient_scorecard(self):
        from pathlib import Path

        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10)
        app.query_params["view"] = "interview"
        app.query_params["demo"] = "1"
        app.session_state["step"] = "scoring"
        app.session_state["mode"] = "video"
        app.session_state["name"] = "Candidate"
        app.session_state["role"] = "Backend Engineer"
        app.session_state["resume_text"] = "Built a REST API."
        app.session_state["agent_id"] = "agent-id"
        app.session_state["interview_started_at"] = time.time()

        with patch(
            "avatar.get_conversation_text",
            return_value=(
                "Interviewer: What system did you build?\n"
                "Interviewer: How did you test it?"
            ),
        ):
            app.run()

        result = app.session_state["result"]
        self.assertTrue(result["insufficient_data"])
        self.assertEqual(result["questions_asked"], 2)
        self.assertEqual(result["questions_answered"], 0)
        self.assertEqual(result["questions_unanswered"], 2)


if __name__ == "__main__":
    unittest.main()
