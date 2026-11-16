# ruff: noqa: E501
"""The public browser demo: a product page that starts a real voice call."""

from __future__ import annotations

import html
import json


def _safe_json(value: object) -> str:
    return (
        json.dumps(value, separators=(",", ":"))
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _tenant_card(tenant: dict[str, str], selected: bool) -> str:
    slug = html.escape(str(tenant["slug"]), quote=True)
    name = html.escape(str(tenant["name"]))
    services = html.escape(str(tenant.get("services", "Home services")))
    pressed = "true" if selected else "false"
    return (
        f'<button class="tenant-card" type="button" data-slug="{slug}" '
        f'aria-pressed="{pressed}">'
        f'<span class="tenant-name">{name}</span>'
        f'<span class="tenant-services">{services}</span>'
        "</button>"
    )


def render_page(tenants: list[dict[str, str]]) -> str:
    selected = tenants[0]["slug"] if tenants else ""
    cards = "\n".join(_tenant_card(tenant, tenant["slug"] == selected) for tenant in tenants)
    tenant_json = _safe_json(tenants)
    return (
        _PAGE.replace("__TENANT_CARDS__", cards)
        .replace("__TENANTS_JSON__", tenant_json)
        .replace("__SELECTED_TENANT__", html.escape(str(selected), quote=True))
    )


_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Forge Voice — the AI receptionist that proves what it did</title>
  <meta name="description" content="A local-first AI receptionist for home-services companies. It answers, books the job, handles emergencies, and records every decision." />
  <link rel="icon" href="data:," />
  <script src="/static/livekit-client.umd.min.js"></script>
  <style>
    :root {
      color-scheme: light dark;
      --bg: #f7f5f0;
      --surface: #ffffff;
      --surface-2: #f0ede6;
      --ink: #1e2420;
      --muted: #69726b;
      --line: #d9d5cb;
      --brand: #145c45;
      --brand-2: #e7f0eb;
      --accent: #c96b2c;
      --danger: #a33a2b;
      --shadow: 0 12px 36px rgba(30, 36, 32, 0.08);
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --bg: #151a17;
        --surface: #1c231f;
        --surface-2: #232b26;
        --ink: #edf1ed;
        --muted: #a7b0a9;
        --line: #354039;
        --brand: #7fd0ae;
        --brand-2: #1f3a30;
        --accent: #e49a64;
        --danger: #ff9a8a;
        --shadow: none;
      }
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; background: var(--bg); color: var(--ink);
      font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
      line-height: 1.55;
    }
    a { color: var(--brand); }
    .site { max-width: 1120px; margin: 0 auto; padding: 0 24px 40px; }
    .topbar {
      display: flex; align-items: center; justify-content: space-between; gap: 16px;
      padding: 22px 0 10px; flex-wrap: wrap;
    }
    .brand { font-weight: 750; letter-spacing: -0.02em; font-size: 1.15rem; color: var(--ink); text-decoration: none; }
    .brand span { color: var(--brand); }
    nav { display: flex; gap: 18px; flex-wrap: wrap; font-size: .92rem; }
    nav a { color: var(--muted); text-decoration: none; }
    nav a:hover { color: var(--brand); }
    .hero { padding: 36px 0 28px; max-width: 780px; }
    .eyebrow { color: var(--accent); font-weight: 700; letter-spacing: .08em; text-transform: uppercase; font-size: .74rem; }
    h1 { font-size: clamp(2.1rem, 5vw, 3.7rem); line-height: 1.05; letter-spacing: -0.045em; margin: 10px 0 16px; }
    .lede { color: var(--muted); font-size: 1.08rem; max-width: 680px; margin: 0 0 18px; }
    .badges { display: flex; flex-wrap: wrap; gap: 8px; }
    .badge {
      border: 1px solid var(--line); background: var(--surface); color: var(--muted);
      border-radius: 999px; padding: 5px 11px; font-size: .8rem;
    }
    .workspace { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(260px, .65fr); gap: 18px; align-items: start; }
    .card { background: var(--surface); border: 1px solid var(--line); border-radius: 18px; box-shadow: var(--shadow); }
    .call-card { padding: 22px; }
    .call-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    h2 { font-size: 1.25rem; letter-spacing: -0.02em; margin: 0; }
    h3 { font-size: .95rem; margin: 0 0 8px; }
    .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--line); display: inline-block; }
    .dot.live { background: #2f9e68; box-shadow: 0 0 0 4px rgba(47, 158, 104, .15); }
    .dot.error { background: var(--danger); }
    .label { display: block; margin: 18px 0 8px; color: var(--muted); font-size: .8rem; font-weight: 650; text-transform: uppercase; letter-spacing: .06em; }
    .tenant-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
    .tenant-card {
      text-align: left; padding: 13px 14px; border-radius: 12px; border: 1px solid var(--line);
      background: var(--surface-2); color: var(--ink); cursor: pointer; font: inherit;
    }
    .tenant-card[aria-pressed="true"] { border-color: var(--brand); background: var(--brand-2); box-shadow: inset 0 0 0 1px var(--brand); }
    .tenant-name { display: block; font-weight: 700; font-size: .95rem; }
    .tenant-services { display: block; color: var(--muted); font-size: .8rem; margin-top: 3px; }
    .actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 16px; }
    button { font: inherit; }
    .primary, .secondary {
      border-radius: 10px; padding: 11px 16px; border: 1px solid transparent; cursor: pointer; font-weight: 700;
    }
    .primary { background: var(--brand); color: var(--surface); }
    .primary:disabled { opacity: .5; cursor: not-allowed; }
    .secondary { background: transparent; color: var(--ink); border-color: var(--line); }
    .secondary:disabled { opacity: .45; cursor: not-allowed; }
    #status {
      margin-top: 14px; padding: 10px 12px; border-radius: 10px; background: var(--surface-2);
      color: var(--muted); font-size: .9rem; min-height: 42px;
    }
    #status.error { color: var(--danger); }
    .transcript-wrap { margin-top: 18px; }
    #transcript {
      min-height: 150px; max-height: 320px; overflow-y: auto; padding: 12px;
      border: 1px solid var(--line); border-radius: 12px; background: var(--bg);
      white-space: pre-wrap; font-size: .94rem;
    }
    .line { margin: 0 0 7px; }
    .line .who { font-weight: 750; }
    .line.agent .who { color: var(--brand); }
    .line.caller .who { color: var(--accent); }
    .empty { color: var(--muted); }
    .call-link { display: none; margin-top: 12px; font-weight: 650; }
    .call-link.show { display: inline-block; }
    .guide { padding: 22px; }
    .guide p { color: var(--muted); font-size: .93rem; }
    .scenario-list { display: grid; gap: 8px; margin: 14px 0 16px; }
    .scenario {
      text-align: left; padding: 10px 12px; border-radius: 10px; border: 1px solid var(--line);
      background: var(--surface-2); color: var(--ink); cursor: pointer; font: inherit;
    }
    .scenario[aria-pressed="true"] { border-color: var(--accent); background: transparent; }
    .script { margin: 0; padding-left: 20px; color: var(--ink); font-size: .9rem; }
    .script li { margin: 0 0 8px; }
    .hint { border-top: 1px solid var(--line); padding-top: 12px; margin-top: 16px; }
    .how, .proof { margin-top: 28px; }
    .steps { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 14px; }
    .step { padding: 18px; }
    .step strong { display: block; margin-bottom: 6px; }
    .step p { color: var(--muted); margin: 0; font-size: .92rem; }
    .proof-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 14px; }
    .proof-card { padding: 18px; }
    .proof-card strong { display: block; margin-bottom: 6px; }
    .proof-card p { color: var(--muted); margin: 0; font-size: .92rem; }
    .proof-link { display: inline-block; margin-top: 16px; font-weight: 700; }
    .disclosure {
      margin-top: 18px; padding: 12px 14px; border-radius: 12px; background: var(--surface-2);
      color: var(--muted); font-size: .84rem;
    }
    footer { margin-top: 34px; padding-top: 18px; border-top: 1px solid var(--line); color: var(--muted); font-size: .82rem; display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
    @media (max-width: 820px) {
      .workspace { grid-template-columns: 1fr; }
      .steps, .proof-grid { grid-template-columns: 1fr; }
    }
    @media (max-width: 480px) {
      .site { padding: 0 16px 30px; }
      .tenant-grid { grid-template-columns: 1fr; }
      .call-card, .guide { padding: 18px; }
    }
  </style>
</head>
<body>
  <div class="site">
    <header class="topbar">
      <a class="brand" href="/">Forge <span>Voice</span></a>
      <nav aria-label="Product">
        <a href="/dashboard">Dashboard</a>
        <a href="/review">Quality review</a>
        <a href="/admin">Business settings</a>
      </nav>
    </header>

    <main>
      <section class="hero">
        <div class="eyebrow">Local voice agent · working demo</div>
        <h1>Answer every call.<br />Book the job.<br />Prove what happened.</h1>
        <p class="lede">
          Forge Voice is an AI receptionist for home-services companies. It answers the phone,
          books the visit, handles emergencies, and leaves a record of every decision. One local
          2B model does the speech and the conversation; the rules own the booking.
        </p>
        <div class="badges">
          <span class="badge">One local model</span>
          <span class="badge">No API keys</span>
          <span class="badge">Synthetic data</span>
          <span class="badge">Local-only demo</span>
        </div>
      </section>

      <section class="workspace" aria-label="Live call demo">
        <div class="card call-card">
          <div class="call-head">
            <h2>Try a call</h2>
            <span id="dot" class="dot" aria-hidden="true"></span>
          </div>
          <span class="label">Choose a business</span>
          <div class="tenant-grid" id="tenant-grid">
            __TENANT_CARDS__
          </div>
          <div class="actions">
            <button id="start" class="primary" type="button">Start call</button>
            <button id="hangup" class="secondary" type="button" disabled>End call</button>
          </div>
          <div id="status" aria-live="polite">Choose a business and start the call.</div>
          <div class="transcript-wrap">
            <h3>Live transcript</h3>
            <div id="transcript"><p class="empty">The conversation appears here as you speak.</p></div>
          </div>
          <a id="call-link" class="call-link" href="/dashboard">Open this call in the dashboard →</a>
          <div class="disclosure">
            <strong>Disclosure:</strong> you are talking to an AI assistant. This demo call is
            recorded for quality and uses synthetic data. Ask for a person at any time.
          </div>
        </div>

        <aside class="card guide">
          <h2>What to try</h2>
          <p>Pick a scenario, then say the lines in your own words. Short turns work best.</p>
          <div class="scenario-list" id="scenario-list">
            <button class="scenario" type="button" data-scenario="book" aria-pressed="true">Book a repair</button>
            <button class="scenario" type="button" data-scenario="emergency" aria-pressed="false">Handle an emergency</button>
            <button class="scenario" type="button" data-scenario="reschedule" aria-pressed="false">Move an appointment</button>
          </div>
          <ol class="script" id="script"></ol>
          <p class="hint">
            Say ZIP and phone digits one at a time. The agent reads the booking back and waits
            for a clear “yes” before it writes anything. The emergency transfer is simulated in
            this local demo.
          </p>
        </aside>
      </section>

      <section class="how">
        <h2>What happens on a call</h2>
        <div class="steps">
          <div class="card step"><strong>1. It answers</strong><p>Greets the caller with the business name and says it is an AI. No hold music.</p></div>
          <div class="card step"><strong>2. It checks the facts</strong><p>Finds the service area, offers real open slots, and collects the name, address and callback number.</p></div>
          <div class="card step"><strong>3. It reads back</strong><p>Repeats the service, time, technician and address. Only an explicit yes commits one booking.</p></div>
        </div>
        <div class="steps">
          <div class="card step"><strong>4. It handles emergencies</strong><p>Gas, fire, flooding, no heat or no cooling get the 911-first script, a ticket and an on-call handoff before the model speaks.</p></div>
          <div class="card step"><strong>5. It keeps a record</strong><p>Transcript, tool calls, timing, outcome and booking ID land in the dashboard from the same call events.</p></div>
          <div class="card step"><strong>6. It proves the limits</strong><p>A 40-call text suite and six live audio calls test safety and completion. The one model miss is shown, not hidden.</p></div>
        </div>
      </section>

      <section class="proof">
        <h2>Why it is different</h2>
        <div class="proof-grid">
          <div class="card proof-card"><strong>The model talks. The rules decide.</strong><p>The 2B model understands and speaks. Deterministic code owns confirmation, writes, emergency triage and handoff, so the model cannot invent a booking.</p></div>
          <div class="card proof-card"><strong>One booking, not a maybe.</strong><p>A read-back, an explicit yes, a one-use token and an idempotent write. A retry returns the same booking; a different payload is a conflict.</p></div>
          <div class="card proof-card"><strong>One local model, end to end.</strong><p>LFM3-Audio-2B handles speech-to-text, the conversation and text-to-speech. No API key, no per-minute bill, no call leaving the machine.</p></div>
          <div class="card proof-card"><strong>Every decision is visible.</strong><p>The dashboard is built from the same call events. You can open a call and see the transcript, tools, timings and exact outcome.</p></div>
        </div>
        <a class="proof-link" href="/dashboard">See the operations dashboard →</a>
      </section>
    </main>

    <footer>
      <span>Forge Voice · local-only synthetic demo · no production SLA</span>
      <span><a href="https://github.com/ArpanSM/forge-voice">Code and evaluation</a></span>
    </footer>
  </div>

  <script>
    const { Room, RoomEvent, Track } = LivekitClient;
    const tenants = __TENANTS_JSON__;
    let selectedTenant = "__SELECTED_TENANT__";
    let room = null;
    let currentCall = null;
    const seen = new Set();

    const startButton = document.getElementById("start");
    const hangupButton = document.getElementById("hangup");
    const status = document.getElementById("status");
    const dot = document.getElementById("dot");
    const transcript = document.getElementById("transcript");
    const callLink = document.getElementById("call-link");
    const scriptList = document.getElementById("script");

    const scripts = {
      book: [
        "“Hi, I need a drain cleaning.”",
        "“My name is Sam Rivera.”",
        "“My address is 12 Alder Street, San Francisco. The ZIP is nine four one zero seven.”",
        "“My phone is four one five, five five five, zero one zero one.”",
        "“Do you have anything Tuesday morning?”",
        "Pick one of the times it offers.",
        "Hear the read-back, then say “Yes, book it.” once."
      ],
      emergency: [
        "“Our AC is out and it is ninety-eight degrees upstairs.”",
        "“There is a newborn baby in the house.”",
        "Give your name, service address, ZIP and callback number.",
        "Follow the 911-first guidance, then the on-call transfer or callback."
      ],
      reschedule: [
        "“I need to move my appointment.”",
        "“Sam Rivera, 12 Alder Street, 94107.”",
        "“Tuesday at 11 would be better.”",
        "Hear the read-back, then say “Yes, that’s the one.”"
      ]
    };

    function showScript(name) {
      scriptList.replaceChildren();
      for (const line of scripts[name] || scripts.book) {
        const item = document.createElement("li");
        item.textContent = line;
        scriptList.appendChild(item);
      }
      document.querySelectorAll(".scenario").forEach((button) => {
        button.setAttribute("aria-pressed", button.dataset.scenario === name ? "true" : "false");
      });
    }

    document.querySelectorAll(".scenario").forEach((button) => {
      button.addEventListener("click", () => showScript(button.dataset.scenario));
    });
    showScript("book");

    document.querySelectorAll(".tenant-card").forEach((button) => {
      button.addEventListener("click", () => {
        selectedTenant = button.dataset.slug;
        document.querySelectorAll(".tenant-card").forEach((other) => {
          other.setAttribute("aria-pressed", other === button ? "true" : "false");
        });
        const tenant = tenants.find((item) => item.slug === selectedTenant);
        setStatus("Ready to call " + (tenant ? tenant.name : selectedTenant) + ".");
      });
    });

    function setStatus(text, state) {
      status.textContent = text;
      status.classList.toggle("error", state === "error");
      dot.className = "dot" + (state === "live" ? " live" : state === "error" ? " error" : "");
    }

    function addLine(who, text) {
      if (!text) return;
      const line = document.createElement("p");
      line.className = "line " + who;
      const label = document.createElement("span");
      label.className = "who";
      label.textContent = who === "agent" ? "Agent: " : "Caller: ";
      line.appendChild(label);
      line.appendChild(document.createTextNode(text));
      transcript.appendChild(line);
      transcript.scrollTop = transcript.scrollHeight;
    }

    function clearTranscript() {
      seen.clear();
      transcript.replaceChildren();
      const empty = document.createElement("p");
      empty.className = "empty";
      empty.textContent = "The conversation appears here as you speak.";
      transcript.appendChild(empty);
    }

    function makeRoom() {
      const next = new Room({ adaptiveStream: true, dynacast: true });
      next.on(RoomEvent.Connected, () => {
        setStatus("Connected. Say hello after the greeting.", "live");
        hangupButton.disabled = false;
        startButton.disabled = true;
      });
      next.on(RoomEvent.Disconnected, () => {
        setStatus("Call ended. The record is ready in the dashboard.");
        startButton.disabled = false;
        hangupButton.disabled = true;
        if (currentCall) {
          callLink.href = "/calls/" + encodeURIComponent(currentCall.call_id);
          callLink.classList.add("show");
        }
      });
      next.on(RoomEvent.TrackSubscribed, (track) => {
        if (track.kind === Track.Kind.Audio) {
          const audio = document.createElement("audio");
          audio.autoplay = true;
          audio.playsInline = true;
          track.attach(audio);
          document.body.appendChild(audio);
          audio.play().catch(() => {});
          setStatus("Agent audio connected. Speak after the greeting.", "live");
        }
      });
      next.on(RoomEvent.TranscriptionReceived, (segments, participant) => {
        const identity = participant && participant.identity ? participant.identity : "";
        for (const segment of segments || []) {
          if (!segment.final) continue;
          const key = (segment.id || segment.text) + identity;
          if (seen.has(key)) continue;
          seen.add(key);
          const who = identity.includes("agent") ? "agent" : "caller";
          addLine(who, segment.text);
        }
      });
      return next;
    }

    startButton.addEventListener("click", async () => {
      startButton.disabled = true;
      clearTranscript();
      callLink.classList.remove("show");
      setStatus("Requesting a short-lived call token…");
      try {
        const identity = "browser-" + Math.random().toString(36).slice(2, 10);
        const response = await fetch("/token", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ tenant: selectedTenant, identity }),
        });
        const data = await response.json();
        if (!response.ok || data.error) {
          throw new Error(data.error || ("HTTP " + response.status));
        }
        currentCall = data;
        room = makeRoom();
        await room.connect(data.url, data.token);
        await room.localParticipant.setMicrophoneEnabled(true);
        setStatus("Connected. Allow the microphone, then wait for the greeting.", "live");
      } catch (error) {
        const message = String(error && error.message ? error.message : error);
        if (message.includes("Permission") || message.includes("NotAllowed")) {
          setStatus("Microphone permission is blocked. Allow it in the browser and try again.", "error");
        } else {
          setStatus("Could not start the call. Check that the local agent is running, then try again.", "error");
        }
        startButton.disabled = false;
      }
    });

    hangupButton.addEventListener("click", async () => {
      if (room) await room.disconnect();
    });
  </script>
</body>
</html>
"""
