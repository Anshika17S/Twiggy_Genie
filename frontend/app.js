"use strict";

const $ = (id) => document.getElementById(id);
const authScreen = $("auth-screen");
const appScreen = $("app-screen");
const authForm = $("auth-form");
const conversation = $("conversation");
const cartItems = $("cart-items");
const trace = $("tool-trace");
const orderStatusList = $("order-status-list");
const SpeechRecognitionApi = window.SpeechRecognition || window.webkitSpeechRecognition;
const speechOutputAvailable = typeof window.speechSynthesis !== "undefined"
  && typeof window.SpeechSynthesisUtterance === "function";
let authMode = "login";
let token = sessionStorage.getItem("twiggyToken") || "";
let sending = false;
let voiceRecognition = null;
let voiceListening = false;
let speakRepliesAloud = false;
const orderStreams = new Map();
const orderStatusCards = new Map();

function setStatus(element, message, isError = false) {
  element.textContent = message || "";
  element.classList.toggle("error", isError);
}

function stripBoldMarkers(text) {
  return String(text || "").replace(/\*\*/g, "");
}

function initializeVoiceControls() {
  const notices = [];
  const micButton = $("mic-button");

  if (typeof SpeechRecognitionApi === "function") {
    voiceRecognition = new SpeechRecognitionApi();
    voiceRecognition.lang = "en-IN";
    voiceRecognition.interimResults = false;
    voiceRecognition.continuous = false;
    voiceRecognition.onstart = () => {
      voiceListening = true;
      micButton.disabled = true;
      setStatus($("chat-status"), "Listening for your message…");
    };
    voiceRecognition.onresult = (event) => {
      const transcript = Array.from(event.results)
        .slice(event.resultIndex)
        .filter((result) => result.isFinal)
        .map((result) => result[0].transcript)
        .join(" ")
        .trim();
      if (!transcript) return;
      const input = $("chat-input");
      input.value = transcript;
      input.focus();
      setStatus($("chat-status"), "Voice message ready. Press Send or Enter to send it.");
    };
    voiceRecognition.onerror = (event) => {
      const errorMessages = {
        "not-allowed": "Microphone permission was denied.",
        "no-speech": "No speech was heard. Try again.",
        "audio-capture": "No microphone is available.",
      };
      setStatus(
        $("chat-status"),
        errorMessages[event.error] || "Voice input could not start.",
        true,
      );
    };
    voiceRecognition.onend = () => {
      voiceListening = false;
      micButton.disabled = sending;
      if ($("chat-status").textContent === "Listening for your message…") {
        setStatus($("chat-status"), "");
      }
    };
  } else {
    micButton.hidden = true;
    notices.push("Voice input isn't supported in this browser.");
  }

  if (!speechOutputAvailable) {
    $("speech-toggle").disabled = true;
    $("speech-toggle").textContent = "Replies aloud unavailable";
    notices.push("Speech output isn't supported in this browser.");
  }
  $("voice-note").textContent = notices.join(" ");
  $("voice-note").hidden = notices.length === 0;
}

function speakReply(text) {
  const reply = stripBoldMarkers(text).trim();
  if (!reply || !speakRepliesAloud || !speechOutputAvailable) return;
  window.speechSynthesis.cancel();
  const utterance = new window.SpeechSynthesisUtterance(reply);
  utterance.lang = "en-IN";
  utterance.onerror = (event) => {
    if (event.error === "canceled" || event.error === "interrupted") return;
    setStatus($("chat-status"), "Speech output could not read this reply.", true);
  };
  window.speechSynthesis.speak(utterance);
}

function setAuthMode(mode) {
  authMode = mode;
  const signup = mode === "signup";
  $("name-field").hidden = !signup;
  $("auth-name").required = signup;
  $("auth-password").autocomplete = signup ? "new-password" : "current-password";
  $("auth-submit").textContent = signup ? "Create account" : "Log in";
  $("login-tab").classList.toggle("active", !signup);
  $("signup-tab").classList.toggle("active", signup);
  $("login-tab").setAttribute("aria-selected", String(!signup));
  $("signup-tab").setAttribute("aria-selected", String(signup));
  setStatus($("auth-status"), "");
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let body = {};
    try {
      body = await response.json();
    } catch {
      body = {};
    }
    const detail = typeof body.detail === "string" ? body.detail : `Request failed (${response.status}).`;
    throw new Error(detail);
  }
  if (response.status === 204) return null;
  return response.json();
}

async function authenticate(event) {
  event.preventDefault();
  const submit = $("auth-submit");
  setStatus($("auth-status"), "One moment…");
  submit.disabled = true;
  const payload = {
    email: $("auth-email").value.trim(),
    password: $("auth-password").value,
  };
  const path = authMode === "signup" ? "/api/auth/signup" : "/api/auth/login";
  if (authMode === "signup") payload.name = $("auth-name").value.trim();
  try {
    const result = await request(path, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    token = result.token;
    sessionStorage.setItem("twiggyToken", token);
    await enterApp();
  } catch (error) {
    setStatus($("auth-status"), error.message, true);
  } finally {
    submit.disabled = false;
  }
}

async function enterApp() {
  authScreen.hidden = true;
  appScreen.hidden = false;
  $("logout-button").hidden = false;
  await Promise.all([loadProfile(), loadHistory(), refreshCart(), restoreLatestOrder()]);
}

function leaveApp() {
  if (voiceListening && voiceRecognition) voiceRecognition.abort();
  if (speechOutputAvailable) window.speechSynthesis.cancel();
  for (const controller of orderStreams.values()) controller.abort();
  orderStreams.clear();
  orderStatusCards.clear();
  orderStatusList.replaceChildren();
  token = "";
  sessionStorage.removeItem("twiggyToken");
  authScreen.hidden = false;
  appScreen.hidden = true;
  $("logout-button").hidden = true;
  $("auth-password").value = "";
  setStatus($("auth-status"), "You’re signed out.");
}

async function loadProfile() {
  try {
    const profile = await request("/api/me");
    $("user-label").textContent = profile.name || profile.email || "";
    $("profile-city").value = profile.city || "";
    $("profile-address").value = profile.address_text || "";
    $("profile-diet").value = profile.diet || "";
    $("profile-allergens").value = (profile.allergens || []).join(", ");
    $("profile-budget").value = profile.default_budget ?? "";
  } catch (error) {
    setStatus($("profile-status"), error.message, true);
  }
}

async function saveProfile(event) {
  event.preventDefault();
  const valueOrNull = (value) => value.trim() || null;
  const rawBudget = $("profile-budget").value.trim();
  const payload = {
    city: valueOrNull($("profile-city").value),
    address_text: valueOrNull($("profile-address").value),
    diet: valueOrNull($("profile-diet").value),
    allergens: $("profile-allergens").value
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean),
    default_budget: rawBudget ? Number(rawBudget) : null,
  };
  try {
    await request("/api/me", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    setStatus($("profile-status"), "Preferences saved.");
  } catch (error) {
    setStatus($("profile-status"), error.message, true);
  }
}

function addMessage(role, content) {
  const bubble = document.createElement("div");
  bubble.className = `message ${role === "user" ? "user-message" : "genie-message"}`;
  const paragraph = document.createElement("p");
  paragraph.textContent = role === "assistant" ? stripBoldMarkers(content) : content || "";
  bubble.append(paragraph);
  conversation.append(bubble);
  conversation.scrollTop = conversation.scrollHeight;
  return paragraph;
}

async function loadHistory() {
  try {
    const history = await request("/api/chat/history");
    conversation.replaceChildren();
    for (const message of history.messages || []) {
      addMessage(message.role, message.content);
    }
    if (!history.messages || history.messages.length === 0) {
      addMessage("assistant", "Hi! Tell me what you’re in the mood for, and I’ll find something that fits.");
    }
  } catch (error) {
    setStatus($("chat-status"), error.message, true);
  }
}

function renderCart(cart) {
  cartItems.replaceChildren();
  const items = cart.items || [];
  if (items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-cart";
    empty.textContent = "Your cart is empty. Ask Genie to find something delicious.";
    cartItems.append(empty);
  } else {
    for (const item of items) {
      const row = document.createElement("div");
      row.className = "cart-item";
      const description = document.createElement("div");
      const name = document.createElement("div");
      name.className = "cart-item-name";
      name.textContent = item.name;
      const meta = document.createElement("p");
      meta.className = "cart-item-meta";
      meta.textContent = `${item.quantity} × ₹${Number(item.price).toFixed(2)}`;
      const total = document.createElement("strong");
      total.textContent = `₹${Number(item.line_total).toFixed(2)}`;
      description.append(name, meta);
      row.append(description, total);
      cartItems.append(row);
    }
  }
  $("cart-subtotal").textContent = `₹${Number(cart.subtotal || 0).toFixed(2)}`;
  $("cart-eta").textContent = cart.eta_minutes ? `Estimated delivery: ${cart.eta_minutes} min` : "";
  setStatus($("cart-status"), "");
}

async function refreshCart() {
  try {
    renderCart(await request("/api/cart"));
  } catch (error) {
    setStatus($("cart-status"), error.message, true);
  }
}

async function restoreLatestOrder() {
  try {
    const orders = await request("/api/orders");
    const latest = orders[0];
    if (!latest) return;
    setOrderStatus(latest.id, `Status: ${latest.status}`);
    if (!["DELIVERED", "CANCELLED"].includes(latest.status)) {
      void trackOrder(latest.id, latest.status);
    }
  } catch (error) {
    setStatus($("chat-status"), error.message, true);
  }
}

function renderPreview(preview) {
  const list = $("preview-items");
  list.replaceChildren();
  for (const item of preview.items || []) {
    const row = document.createElement("div");
    row.className = "preview-item";
    const name = document.createElement("span");
    name.textContent = `${item.quantity} × ${item.name}`;
    const total = document.createElement("strong");
    total.textContent = `₹${Number(item.line_total).toFixed(2)}`;
    row.append(name, total);
    list.append(row);
  }
  $("preview-total").textContent = `₹${Number(preview.total || 0).toFixed(2)}`;
  $("preview-eta").textContent = `Estimated delivery: ${preview.eta_minutes} min`;
  $("preview-warning").textContent = preview.budget_warning || "";
  $("preview-note").textContent = "";
  $("preview-card").hidden = false;
}

function addToolTrace(call) {
  const entry = document.createElement("div");
  entry.className = "trace-entry";
  const name = document.createElement("strong");
  name.textContent = call.name;
  const args = document.createElement("pre");
  args.textContent = JSON.stringify(call.arguments || {}, null, 2);
  const summary = document.createElement("p");
  summary.textContent = "Running…";
  entry.append(name, args, summary);
  trace.append(entry);
  return summary;
}

function setOrderStatus(orderId, message) {
  let status = orderStatusCards.get(orderId);
  if (!status) {
    const card = document.createElement("section");
    card.className = "order-status-card";
    const heading = document.createElement("strong");
    heading.textContent = `Order #${orderId}`;
    status = document.createElement("p");
    status.className = "order-status-value";
    card.append(heading, status);
    orderStatusList.append(card);
    orderStatusCards.set(orderId, status);
  }
  status.textContent = message;
}

async function consumeEventStream(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  const consumeBlock = (block) => {
    let eventName = "message";
    const dataLines = [];
    for (const line of block.split(/\r?\n/)) {
      if (line.startsWith("event:")) eventName = line.slice(6).trim();
      if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
    }
    if (dataLines.length) onEvent(eventName, JSON.parse(dataLines.join("\n")));
  };
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() || "";
    for (const block of blocks) consumeBlock(block);
    if (done) break;
  }
  if (buffer.trim()) consumeBlock(buffer);
}

async function trackOrder(orderId, initialStatus = null) {
  if (!Number.isSafeInteger(orderId) || orderId <= 0 || orderStreams.has(orderId)) return;
  const controller = new AbortController();
  orderStreams.set(orderId, controller);
  setOrderStatus(
    orderId,
    initialStatus ? `Status: ${initialStatus}` : "Connecting to live tracking…",
  );
  try {
    const response = await fetch(`/api/orders/${encodeURIComponent(orderId)}/events`, {
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "text/event-stream",
      },
      signal: controller.signal,
    });
    if (!response.ok) {
      let body = {};
      try {
        body = await response.json();
      } catch {
        body = {};
      }
      throw new Error(typeof body.detail === "string" ? body.detail : `Tracking failed (${response.status}).`);
    }
    await consumeEventStream(response, (eventName, data) => {
      if (eventName === "status") {
        setOrderStatus(orderId, `Status: ${data.status}`);
      } else if (eventName === "error") {
        setOrderStatus(orderId, data.message || "Live tracking stopped.");
      }
    });
  } catch (error) {
    if (!controller.signal.aborted) {
      setOrderStatus(orderId, `Live tracking unavailable: ${error.message}`);
    }
  } finally {
    if (orderStreams.get(orderId) === controller) orderStreams.delete(orderId);
  }
}

function processEvent(eventName, data, assistantMessage, traceState) {
  if (eventName === "text") {
    const combined = traceState.pendingAsterisks + (data.delta || "");
    const trailingAsterisks = combined.match(/\*+$/);
    traceState.pendingAsterisks = trailingAsterisks ? trailingAsterisks[0] : "";
    const visible = traceState.pendingAsterisks
      ? combined.slice(0, -traceState.pendingAsterisks.length)
      : combined;
    assistantMessage.textContent += stripBoldMarkers(visible);
  } else if (eventName === "tool_call") {
    traceState.currentSummary = addToolTrace(data);
  } else if (eventName === "tool_result") {
    const summary = traceState.currentSummary;
    if (summary) {
      summary.textContent = data.ok
        ? data.summary || "Complete."
        : data.error || data.summary || "Tool failed.";
      traceState.currentSummary = null;
    }
    if (data.name === "place_order" && data.ok) {
      void trackOrder(data.order_id);
    }
  } else if (eventName === "cart") {
    renderCart(data);
  } else if (eventName === "preview") {
    renderPreview(data);
  } else if (eventName === "done") {
    assistantMessage.textContent += stripBoldMarkers(traceState.pendingAsterisks);
    traceState.pendingAsterisks = "";
    if (!data.pending_confirmation) $("preview-card").hidden = true;
    if (data.requires_second_yes) {
      $("preview-note").textContent = "This is a high-value order. A second clear “yes” is required.";
    }
    setStatus($("chat-status"), "");
  } else if (eventName === "error") {
    assistantMessage.textContent += stripBoldMarkers(traceState.pendingAsterisks);
    traceState.pendingAsterisks = "";
    assistantMessage.textContent += `${assistantMessage.textContent ? "\n" : ""}${data.message || "Something went wrong."}`;
    setStatus($("chat-status"), data.message || "Something went wrong.", true);
  }
  conversation.scrollTop = conversation.scrollHeight;
}

function setSending(value) {
  sending = value;
  $("chat-submit").disabled = value;
  $("chat-input").disabled = value;
  $("mic-button").disabled = value || voiceListening;
  $("preview-yes").disabled = value;
  $("preview-no").disabled = value;
}

async function sendMessage(text) {
  const message = text.trim();
  if (!message || sending) return;
  addMessage("user", message);
  const assistantMessage = addMessage("assistant", "");
  setSending(true);
  setStatus($("chat-status"), "Genie is thinking…");
  const traceState = { currentSummary: null, pendingAsterisks: "" };
  let turnCompleted = false;
  let turnHadError = false;

  function dispatch(eventName, data) {
    if (eventName === "done") turnCompleted = true;
    if (eventName === "error") turnHadError = true;
    processEvent(eventName, data, assistantMessage, traceState);
  }

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
        Accept: "text/event-stream",
      },
      body: JSON.stringify({ message }),
    });
    if (!response.ok) {
      let body = {};
      try {
        body = await response.json();
      } catch {
        body = {};
      }
      throw new Error(typeof body.detail === "string" ? body.detail : `Chat failed (${response.status}).`);
    }

    await consumeEventStream(response, dispatch);
    if (!assistantMessage.textContent && !traceState.currentSummary) {
      assistantMessage.textContent = "Genie finished this turn.";
    }
    if (turnCompleted && !turnHadError) {
      speakReply(assistantMessage.textContent);
    }
    if (!$("preview-card").hidden) await refreshCart();
  } catch (error) {
    assistantMessage.textContent = stripBoldMarkers(error.message);
    setStatus($("chat-status"), error.message, true);
  } finally {
    setSending(false);
    $("chat-input").focus();
  }
}

async function sendChatForm(event) {
  event.preventDefault();
  const input = $("chat-input");
  const message = input.value;
  input.value = "";
  await sendMessage(message);
}

async function respondToPreview(answer) {
  await sendMessage(answer);
  if (answer === "no") $("preview-card").hidden = true;
}

$("login-tab").addEventListener("click", () => setAuthMode("login"));
$("signup-tab").addEventListener("click", () => setAuthMode("signup"));
authForm.addEventListener("submit", authenticate);
$("logout-button").addEventListener("click", leaveApp);
$("profile-form").addEventListener("submit", saveProfile);
$("chat-form").addEventListener("submit", sendChatForm);
$("refresh-cart").addEventListener("click", refreshCart);
$("preview-yes").addEventListener("click", () => respondToPreview("yes"));
$("preview-no").addEventListener("click", () => respondToPreview("no"));
$("mic-button").addEventListener("click", () => {
  if (!voiceRecognition || sending || voiceListening) return;
  try {
    voiceRecognition.start();
  } catch (error) {
    setStatus($("chat-status"), `Voice input could not start: ${error.message}`, true);
  }
});
$("speech-toggle").addEventListener("click", () => {
  if (!speechOutputAvailable) return;
  speakRepliesAloud = !speakRepliesAloud;
  $("speech-toggle").textContent = `Replies aloud: ${speakRepliesAloud ? "On" : "Off"}`;
  $("speech-toggle").setAttribute("aria-pressed", String(speakRepliesAloud));
  if (!speakRepliesAloud) window.speechSynthesis.cancel();
});

initializeVoiceControls();

if (token) {
  enterApp().catch((error) => {
    setStatus($("auth-status"), error.message, true);
    leaveApp();
  });
}
