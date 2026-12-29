"""Natural language intent retrieval. Answer facts are always rendered from this session."""

import math
import re
from collections import Counter
from functools import lru_cache

from fastapi import HTTPException

from .harness import providers

EXAMPLES = {
    "start_monitoring": "start|how do I start monitoring|how to capture traffic|what does start protection do|how do I use protect|get started|how does this work|how can I run a scan",
    "capture_scope": "what are packet headers|what are ports|connection monitoring|what can you see|what does protect capture|what do you monitor|which sites did I visit|can you see encrypted https traffic|what data is collected|my browsing history|what can hellix detect|what can you do|what can protect see|what is npcap|how does tcp work",
    "storage_privacy": "privacy|where are sessions stored|are my passwords safe|do you save data|is it private|delete history|who sees my data|what stays on this device|do you store my IP address",
    "simulation": "how to try a demo|what is a simulation|show me an example|what is the sample|run a simulation",
    "summary": "am I under attack|have I been attacked|summarize my session|what happened|am I safe|any risks|is my device safe|anything suspicious|did anything dangerous happen|was I hacked|any threats|what should I review|any findings|show report|how many alerts were there|give me a summary|was the attack successful|what was blocked|did the refund go through",
    "evidence": "why|how do you know|show proof|explain the evidence|what supports this conclusion|why was it flagged|why was this blocked|can you prove it|how confident are you|why inconclusive|which records are signed|why did you say that",
    "simple": "explain simply|explain in simple terms|explain like I'm a beginner|what does that mean|make it easy|plain english|explain like I am five",
    "technical": "technical explanation|technical details|show architecture|how did the AI work|what did the models do|what is the pipeline|what stages ran",
    "missing_sources": "what if evidence was missing|what would change without audit|remove authorization record|what if the ledger was missing|remove a source|compare results|what if a source disappeared|what is missing",
    "rules": "which detections fired|what rules matched|tell me about the file|what is sigma|what did yara find|detection signals|which tools were used|file hash|what triggered this",
    "next_steps": "what should I do next|what can I do about it|how do I fix this|how do I stay safe|recommendations|what now|how do I protect myself|next steps",
    "traffic": "how many traffic groups are there|how much traffic|how many packets|how many connections|what ports were used|how many bytes|data usage|how long did it run|were any packets dropped",
}


def features(text):
    words = re.findall("[a-z0-9]+", text.lower())
    terms = Counter()
    for word in words:
        if word in {
            "about",
            "anything",
            "something",
            "give",
            "tell",
            "list",
            "please",
            "on",
            "can",
            "any",
            "a",
            "the",
            "is",
            "i",
            "you",
            "of",
            "are",
            "do",
            "my",
            "me",
            "it",
            "was",
            "to",
            "this",
            "in",
            "for",
        }:
            continue
        terms[word] += 2
        word = " " + word + " "
        terms.update("~" + word[i : i + 3] for i in range(len(word) - 2))
    return terms


def norm(vec, idf):
    row = {k: v * idf.get(k, 5) for k, v in vec.items()}
    scale = math.sqrt(sum(x * x for x in row.values())) or 1
    return {k: v / scale for k, v in row.items()}


@lru_cache(maxsize=1)
def train():
    docs = [
        (kind, features(text))
        for kind, examples in EXAMPLES.items()
        for text in examples.split("|")
    ]
    count = Counter(k for _, row in docs for k in row)
    idf = {k: 1 + math.log((1 + len(docs)) / (1 + n)) for k, n in count.items()}
    return idf, [(kind, norm(row, idf)) for kind, row in docs]


def classify(question):
    idf, docs = train()
    terms = features(question)
    if not any(
        term in idf
        and not term.startswith("~")
        and term
        not in {
            "what",
            "when",
            "how",
            "can",
            "did",
            "would",
            "should",
            "many",
            "much",
            "which",
            "or",
            "does",
            "on",
            "and",
            "your",
            "that",
        }
        for term in terms
    ):
        return "unknown"
    query = norm(terms, idf)
    scores = sorted(
        ((sum(value * query.get(k, 0) for k, value in row.items()), kind) for kind, row in docs),
        reverse=True,
    )
    votes = Counter()
    for score, kind in scores[:5]:
        votes[kind] += score**4
    return votes.most_common(1)[0][0] if scores[0][0] >= 0.24 else "unknown"


def intent(question, provider):
    if provider == "openrouter":
        from . import openrouter

        if openrouter.current() and providers.SLOTS.acquire(blocking=False):
            try:
                try:
                    future = providers.WORKERS.submit(
                        openrouter.choose, question, [*EXAMPLES, "unknown"]
                    )
                except RuntimeError:
                    providers.SLOTS.release()
                    raise
                future.add_done_callback(lambda _: providers.SLOTS.release())
                topic = future.result(timeout=14)
                if topic in EXAMPLES:
                    return topic, "GLM 5.3 Free · OpenRouter"
            except openrouter.RoutingUnavailable as exc:
                return classify(question), f"offline fallback · {exc}"
            except TimeoutError:
                return classify(question), "offline fallback · GLM timed out"
            except Exception:  # noqa: BLE001 - an unavailable model must not prevent a local answer
                return classify(question), "offline fallback"
        return classify(question), "offline fallback"
    if (
        provider != "offline"
        and providers.configured(provider)
        and providers.SLOTS.acquire(blocking=False)
    ):
        try:
            try:
                future = providers.WORKERS.submit(
                    providers.exchange,
                    provider == "cloud",
                    [*EXAMPLES, "unknown"],
                    [],
                    False,
                    4,
                    question,
                )
            except RuntimeError:
                providers.SLOTS.release()
                raise
            future.add_done_callback(lambda _: providers.SLOTS.release())
            choice, _ = future.result(timeout=4)
            if choice in EXAMPLES:
                return choice, provider
        except Exception:  # noqa: BLE001 - provider failures must stay outside answers
            return classify(question), "offline fallback"
    return classify(question), "offline" if provider == "offline" else "offline fallback"


HELP = {
    "start_monitoring": "Choose your own adapter in Settings, then select Start protection. Use the device normally and select Stop & investigate. You can discard the session instead. Monitoring is passive and cannot block traffic.",
    "capture_scope": "Packet mode counts TCP and UDP traffic involving this device on one adapter. TCP mode samples established connections about once a second and can miss short ones. I cannot read encrypted pages, inspect downloaded files or verify account changes from these counts.",
    "storage_privacy": "Protect keeps up to 25 sessions and 25 Range exercises in local SQLite history. Live records use temporary peer labels, ports, times and counts. No packet bodies, URLs or raw IPs are saved. You can delete a session from History. Chat is temporary. Only optional online routing sends your question off this device.",
    "simulation": "Range lets you investigate six fictional environments offline. The refund demo replays signed training records and seven example tool reports. Compare the conclusion with the ledger record removed. No real money moves and the demo opens no device sensor.",
    "unknown": "I can explain monitoring, privacy, traffic, findings, evidence or next steps. Try “What happened?” or “What would change without the audit record?”",
}


def answer(data, doc):
    question = data.get("question")
    provider = data.get("provider", "offline")
    if (
        not isinstance(question, str)
        or not 1 <= len(question.strip()) <= 500
        or provider not in ("offline", "ollama", "cloud", "openrouter")
    ):
        raise HTTPException(422, "Ask a question of up to 500 characters.")
    result = doc and doc.get("result")
    if result and data.get("digest") != result["digest"]:
        raise HTTPException(409, "The report changed. Reopen it from History.")
    topic, engine = intent(question, provider)

    def say(text, refs=()):
        return {"answer": text, "citations": list(refs), "topic": topic, "engine": engine}

    if topic == "unknown" and result and re.search(r"\bHX-\d{4}\b", question.upper()):
        topic = "summary"
    if topic in HELP:
        return say(HELP[topic])
    if not result:
        return say(
            "I need a completed investigation to answer that. Open a report from History or try the refund demo. An empty capture cannot establish safety."
        )
    if doc.get("portal"):
        from .campus import NEXT, WHY

        refs = doc["portal"]["refs"]
        if topic == "missing" or "missing" in question.lower():
            return say(
                "The log contains portal responses. To check for a grade change, obtain an independent audit record of a write and match its account and time.",
                refs,
            )
        if topic == "next_steps":
            return say(NEXT if refs else "Check the response log for unexpected refusals.", refs)
        if topic == "technical" or "model" in question.lower():
            return say(
                "IDS-01 checks HTTP responses. Machine learning does not trigger this rule.", refs
            )
        if topic in {"summary", "simple", "evidence", "rules", "missing"} or any(
            x in question.lower()
            for x in (
                "403",
                "rule",
                "intrusion",
                "detect",
                "denied",
                "hack",
                "why",
                "alert",
                "access",
                "marks",
                "student",
            )
        ):
            return say(
                (
                    WHY
                    + " The portal refused these requests. No successful access is established. Check whether the links were shown by mistake."
                )
                if refs
                else "No IDS-01 alert. Fewer than three distinct staff pages were denied in any 60-second window. This does not establish safety.",
                refs,
            )
        return say("Ask what happened, why the rule fired or what to check next.")
    demo = doc["mode"] == "demo"
    agent = result["agent"]
    refs = agent["citations"]
    trace = agent["changes"]
    tools = result["ecosystem"]
    prefix = "Simulation · " if demo else ""
    group = next((g for g in doc["groups"] if g["case"] == result["case"]), None)
    if demo:
        requested = re.search(r"\bHX-\d{4}\b", question.upper())
        match = (
            next((d for d in result["decisions"] if d["id"] == requested[0]), None)
            if requested
            else None
        )
        if requested and not match:
            return say("That transaction is not in this simulation.")
        if (
            not requested
            and re.search(r"\bblocked\b", question.lower())
            and "missing" not in question.lower()
        ):
            match = next((d for d in result["decisions"] if d["verdict"] == "Blocked"), None)
        if match and match["id"] != result["case"]:
            return say(
                prefix
                + match["id"]
                + " · "
                + match["verdict"]
                + ". "
                + match["reason"]
                + " Select that transaction for more checks.",
                match["support"],
            )
    lesson = result.get("lesson")
    if demo and lesson and topic == "next_steps" and doc["exercise"]["focus"] == result["case"]:
        prompts = {
            "bank": "Return to Range and compare the audit record with the policy decision. Withhold the ledger entry and check how much the other sources can prove.",
            "shop": "Compare a successful web response with an actual order record. Replay the gateway variation to see what a verified block looks like.",
            "access": "Compare the last enrollment change with the sign-in time. Try a direct grant and a revoked device to see how the trust decision changes.",
            "files": "Compare the training file with a different inventory. A matching file fingerprint connects the two records. You still need evidence of execution.",
            "office": "Verify the supplier using a known contact. Compare the approval with independent confirmations, then check whether the witnesses share a parent organization.",
            "lab": "Compare your eight training labels with the separate audit. Try a different first round and check which examples the model asks for next.",
        }
        return say(prefix + prompts[doc["exercise"]["room"]], lesson["refs"])
    if demo and lesson and topic in ("summary", "simple", "evidence"):
        return say(
            prefix
            + doc["label"]
            + " · "
            + lesson["headline"]
            + ". "
            + lesson["reason"].rstrip(".")
            + ". Attack outcome · "
            + result["outcome"]
            + ".",
            lesson["refs"],
        )
    if topic == "summary" and demo:
        counts = Counter(d["verdict"] for d in result["decisions"])
        return say(
            prefix
            + f"{len(result['decisions'])} transactions. "
            + ", ".join(f"{n} {name.lower()}" for name, n in counts.items())
            + f". Selected {result['case']} · {result['outcome']}. "
            + agent["summary"],
            refs,
        )
    if topic == "traffic":
        if demo:
            return say(
                f"Simulation · {doc['count']} recorded events across {len(result['decisions'])} transactions. No packets were captured.",
                refs,
            )
        unit = "packets" if doc["mode"] == "packets" else "connection observations"
        volume = f" {doc['bytes']:,} observed bytes." if doc["mode"] == "packets" else ""
        ports = ", ".join(map(str, sorted({g["port"] for g in doc["groups"]})[:10]))
        return say(
            f"{doc['count']:,} {unit} over {doc['seconds']} seconds.{volume} Ports include {ports}. Driver drops: {doc['dropped'] if doc['dropped'] is not None else 'unknown'}. Excluded: {doc['excluded']}.",
            refs,
        )
    if topic == "missing_sources":
        if not trace:
            return say(
                prefix
                + "No single recorded source removal produced a different outcome. A signed policy decision, application action and audit record are needed to confirm an unauthorized change.",
                refs,
            )
        return say(
            prefix
            + " ".join(
                f"Without {row['source']}, the result becomes {row['outcome']}." for row in trace
            ),
            [i for row in trace for i in row["ids"]],
        )
    if topic == "rules":
        matches = tools["matches"]
        if tools["sigma"]["state"] != "ready":
            return say(prefix + "The local rules were unavailable. Coverage is incomplete.")
        if not matches:
            return say(
                prefix
                + "No local rule matched this selection. A network summary does not contain file contents or application records. This cannot establish safety.",
                refs,
            )
        return say(
            prefix
            + f"{len(matches)} local matches including "
            + ", ".join(m["title"] for m in matches[:4])
            + ". They suggest checks. Only the original evidence can verify impact.",
            sorted({i for m in matches for i in m["events"]}),
        )
    if topic == "technical":
        return say(
            prefix
            + f"{len(result['stages'])} stages ran in {result['elapsed_ms']} ms. Source reads: {len(agent['trace'])}. "
            + (
                "The three-source check requires ordered signed records with matching identifiers and independent signing domains."
                if demo
                else "Network summaries contain no request paths or file bodies. Request classifiers cannot score them. Port and volume checks only flag items for review."
            ),
            refs,
        )
    if topic == "next_steps":
        return say(
            prefix
            + (
                agent["next"]
                if demo
                else "Check which apps were running and whether the traffic was expected. Review encryption settings for flagged ports. For unrecognized activity, collect application and account audit records before deciding what happened."
            ),
            refs,
        )
    if demo:
        if topic == "simple" and result["case"] == "HX-1042":
            return say(
                prefix
                + "A refund was refused, but the service went ahead and the ledger recorded the change. The ledger is like a bank statement. It tells us the balance actually changed.",
                refs,
            )
        return say(
            prefix + result["case"] + " · " + result["outcome"] + ". " + agent["summary"], refs
        )
    if topic == "evidence" and group:
        return say(
            f"The selected record shows {group['count']} "
            + ("packets" if doc["mode"] == "packets" else "connection observations")
            + f" on {group['protocol']} port {group['port']}. "
            + (group["review"] or "No port or volume flag was raised.")
            + " There is no signed application or audit record here.",
            refs,
        )
    if topic == "simple":
        return say(
            "We saw traffic moving between this device and other computers. We cannot tell what was inside it or what happened to an account. A review flag is a reason to check for more evidence.",
            refs,
        )
    reason = (group["review"] if group else "") or "No port or volume review flag on this group."
    return say(
        f"{doc['reviews']} of {len(doc['groups'])} groups need review. {reason} We can see traffic, but cannot establish whether a website or account changed. The outcome remains inconclusive.",
        refs,
    )
