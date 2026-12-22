# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1"]
# ///
"""Loop safety tests with scripted model replies. No API calls: uv run test_agent.py"""
import time, unittest
from types import SimpleNamespace as NS

import agent, tools


def use(name, args, i=0):
    return NS(type="tool_use", id=f"c{i}", name=name, input=args)


def reply(*blocks, stop="tool_use"):
    return NS(stop_reason=stop, content=list(blocks), usage=NS(input_tokens=1, output_tokens=1))


END = reply(NS(type="text", text="done"), stop="end_turn")
TICKET = {"queue": "incidents", "summary": "checkout errors", "priority": "high"}


class Fake:
    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []
        self.messages = NS(create=self.create)
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **params):
        self.seen.append(params)
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


class LoopTests(unittest.TestCase):
    def setUp(self):
        tools.TICKETS.clear()

    def run_with(self, *replies, approve=lambda *_: True, **kw):
        fake = Fake(*replies)
        return agent.run_agent("t", approve=approve, client=fake, **kw), fake

    def test_step_limit(self):
        result, fake = self.run_with(reply(use("search_runbooks", {"query": "x"})), max_steps=3)
        self.assertEqual((result["status"], len(fake.seen)), ("max_steps", 3))

    def test_denied_ticket_is_not_created(self):
        result, _ = self.run_with(reply(use("create_ticket", TICKET)), END, approve=lambda *_: False)
        self.assertTrue(result["steps"][0]["is_error"])
        self.assertEqual(tools.TICKETS, [])

    def test_truthy_string_is_not_approval(self):
        self.run_with(reply(use("create_ticket", TICKET)), END, approve=lambda *_: "no")
        self.assertEqual(tools.TICKETS, [])

    def test_crashing_approver_denies(self):
        def boom(*_):
            raise RuntimeError("approval service down")
        self.run_with(reply(use("create_ticket", TICKET)), END, approve=boom)
        self.assertEqual(tools.TICKETS, [])

    def test_duplicate_ticket(self):
        self.run_with(reply(use("create_ticket", TICKET)), reply(use("create_ticket", TICKET)), END)
        self.assertEqual(len(tools.TICKETS), 1)

    def test_tool_errors_go_back_to_model(self):
        result, _ = self.run_with(reply(use("get_service_status", {"service": "nope"}), use("rm_rf", {}, 1)), END)
        self.assertEqual([s["is_error"] for s in result["steps"]], [True, True])
        self.assertEqual(result["status"], "completed")

    def test_parallel_results_in_one_message(self):
        _, fake = self.run_with(reply(use("search_runbooks", {"query": "a"}), use("search_runbooks", {"query": "b"}, 1)), END)
        self.assertEqual(len(fake.seen[1]["messages"][2]["content"]), 2)

    def test_truncated_and_refused_run_no_tools(self):
        for stop, status in (("max_tokens", "truncated"), ("refusal", "refused")):
            result, _ = self.run_with(reply(use("create_ticket", TICKET), stop=stop))
            self.assertEqual((result["status"], result["steps"], tools.TICKETS), (status, [], []))

    def test_slow_read_tool_times_out(self):
        original, limit = tools.REGISTRY["search_runbooks"], agent.TOOL_TIMEOUT_S
        tools.REGISTRY["search_runbooks"] = lambda **_: time.sleep(0.3)
        agent.TOOL_TIMEOUT_S = 0.05
        try:
            result, _ = self.run_with(reply(use("search_runbooks", {"query": "x"})), END)
            self.assertIn("timed out", result["steps"][0]["output"])
        finally:
            tools.REGISTRY["search_runbooks"], agent.TOOL_TIMEOUT_S = original, limit


if __name__ == "__main__":
    unittest.main(verbosity=2)
