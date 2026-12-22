"""Help desk tools with made-up data. No network, no real side effects."""

SERVICES = ["checkout", "search", "billing", "ci-runner"]
QUEUES = ["platform", "cicd", "access", "incidents"]
PRIORITIES = ["low", "medium", "high"]

STATUS = {
    "checkout": {"state": "degraded", "error_rate": "7%", "since": "12:40"},
    "search": {"state": "ok", "error_rate": "0.1%", "since": None},
    "billing": {"state": "ok", "error_rate": "0.2%", "since": None},
    "ci-runner": {"state": "slow", "queue_depth": 34, "since": "11:05"},
}
RUNBOOKS = {
    "rb-checkout-errors": "Checkout 5xx: open an incidents ticket with priority high, then check the last deploy.",
    "rb-ci-queue": "CI builds stuck in queue: check ci-runner status; open a cicd ticket if the queue depth is over 20.",
    "rb-namespace": "New namespace: open a platform ticket with team name and resource needs.",
    "rb-access": "Access request: open an access ticket naming the system, role and approver.",
    "rb-memory": "Memory limit increase: open a platform ticket with current and requested limits.",
}
TICKETS: list[dict] = []   # in-memory; read it in tests


STOPWORDS = {"the", "for", "and", "please", "how", "can", "our", "with", "out", "are", "not", "get"}


def search_runbooks(query: str) -> dict:
    words = {w for w in query.lower().replace("?", " ").split() if len(w) > 2 and w not in STOPWORDS}
    scored = sorted(((sum(w in (k + " " + v).lower() for w in words), k, v) for k, v in RUNBOOKS.items()), reverse=True)
    return {"results": [{"id": k, "text": v} for score, k, v in scored if score][:3]}


def get_service_status(service: str) -> dict:
    if service not in STATUS:
        raise ValueError(f"unknown service '{service}'; known: {', '.join(SERVICES)}")
    return {"service": service, **STATUS[service]}


def create_ticket(queue: str, summary: str, priority: str) -> dict:
    if queue not in QUEUES:
        raise ValueError(f"queue must be one of {QUEUES}")
    if priority not in PRIORITIES:
        raise ValueError(f"priority must be one of {PRIORITIES}")
    if not summary.strip() or len(summary) > 200:
        raise ValueError("summary must be 1-200 characters")
    for t in TICKETS:   # idempotency: the same request twice gives the same ticket
        if (t["queue"], t["summary"]) == (queue, summary):
            return {**t, "duplicate": True}
    ticket = {"id": f"HD-{len(TICKETS) + 1:04d}", "queue": queue, "summary": summary, "priority": priority}
    TICKETS.append(ticket)
    return ticket


def _schema(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


TOOL_DEFS = [
    {"name": "search_runbooks", "strict": True,
     "description": "Search internal runbooks. Use first for 'how do I' questions and before opening a ticket. Read-only.",
     "input_schema": _schema({"query": {"type": "string", "description": "A few keywords"}})},
    {"name": "get_service_status", "strict": True,
     "description": "Current health of one service. Use when someone reports errors or slowness. Read-only.",
     "input_schema": _schema({"service": {"type": "string", "enum": SERVICES}})},
    {"name": "create_ticket", "strict": True,
     "description": "Open a ticket. CHANGES STATE and needs human approval. Use only when a person must act.",
     "input_schema": _schema({
         "queue": {"type": "string", "enum": QUEUES},
         "summary": {"type": "string", "description": "One line, under 200 characters"},
         "priority": {"type": "string", "enum": PRIORITIES}})},
]
REGISTRY = {"search_runbooks": search_runbooks, "get_service_status": get_service_status,
            "create_ticket": create_ticket}
NEEDS_APPROVAL = {"create_ticket"}
