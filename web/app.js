const video = document.getElementById("video");
const canvas = document.getElementById("canvas");
const ctx = canvas.getContext("2d");
const modePill = document.getElementById("modePill");
const fpsPill = document.getElementById("fpsPill");
const gestureTxt = document.getElementById("gestureTxt");
const actionTxt = document.getElementById("actionTxt");
const wasmStatus = document.getElementById("wasmStatus");
const voiceStatus = document.getElementById("voiceStatus");
const toggleBtn = document.getElementById("toggleBtn");
const voiceBtn = document.getElementById("voiceBtn");
const actionLink = document.getElementById("actionLink");
const volTxt = document.getElementById("volTxt");
const volFill = document.getElementById("volFill");
const mapperList = document.getElementById("mapperList");
const startBtn = document.getElementById("startBtn");

let wasm = null;
let volume = 60;
let lastT = performance.now();
let camStream = null, handsObj = null, loopActive = false, session = 0;
let audioCtx = null;
const HOLD_MS = 350;
const GRACE_MS = 200;
const lastSeen = [{ gid: 0, t: 0 }, { gid: 0, t: 0 }];

const DEFAULT_RIGHT_MAP = {
  1: { label: "R: Thumb", url: "https://www.google.com" },
  2: { label: "R: Thumb+Pinky", url: "https://chat.openai.com" },
  3: { label: "R: Index", url: "https://web.whatsapp.com" },
  4: { label: "R: Middle", url: "https://www.youtube.com" },
  5: { label: "R: Ring+Pinky", url: "https://open.spotify.com" },
  6: { label: "R: Pinky", url: "https://discord.com/app" },
};

function isSafeUrl(u) {
  try { return new URL(u).protocol === "https:"; } catch { return false; }
}

function loadMap() {
  const map = structuredClone(DEFAULT_RIGHT_MAP);
  try {
    const saved = JSON.parse(localStorage.getItem("gc_right_map") || "{}");
    for (const id in map) if (isSafeUrl(saved?.[id]?.url)) map[id].url = saved[id].url;
  } catch {}
  return map;
}
let rightMap = loadMap();

function renderMapper() {
  mapperList.innerHTML = "";
  Object.entries(rightMap).forEach(([id, item]) => {
    const row = document.createElement("div");
    row.className = "map-row";
    const lbl = document.createElement("span");
    lbl.textContent = item.label;
    const inp = document.createElement("input");
    inp.value = item.url;
    inp.onchange = () => {
      const u = inp.value.trim();
      if (!isSafeUrl(u)) { inp.value = rightMap[id].url; actionTxt.textContent = "Only https:// links"; return; }
      rightMap[id].url = u;
      try { localStorage.setItem("gc_right_map", JSON.stringify(rightMap)); } catch {}
    };
    row.append(lbl, inp);
    mapperList.appendChild(row);
  });
}

async function loadWasm() {
  try {
    const res = await fetch("./gesture_engine.wasm");
    const { instance } = await WebAssembly.instantiate(await res.arrayBuffer());
    wasm = instance.exports;
    wasm.reset_engine();
    wasmStatus.textContent = "Rust + Wasm Ready";
  } catch (e) {
    wasmStatus.textContent = "Wasm Error: " + e.message;
  }
}

function dist(a, b) { return Math.hypot(a.x - b.x, a.y - b.y); }

function fingerStates(lms) {
  const size = Math.max(dist(lms[0], lms[9]), 1e-6);
  const thumbOpen = dist(lms[4], lms[17]) > dist(lms[2], lms[17]) * 1.15 && dist(lms[4], lms[5]) > size * 0.42;
  const tips = [8, 12, 16, 20], pips = [6, 10, 14, 18];
  return [thumbOpen ? 1 : 0, ...tips.map((t, i) => (lms[t].y < lms[pips[i]].y - size * 0.1 ? 1 : 0))];
}

function playBeep(freq = 520) {
  try {
    const ac = audioCtx ||= new (window.AudioContext || window.webkitAudioContext)();
    const osc = ac.createOscillator(), g = ac.createGain();
    g.gain.value = volume / 200;
    osc.frequency.value = freq;
    osc.connect(g); g.connect(ac.destination);
    osc.start(); osc.stop(ac.currentTime + 0.12);
  } catch {}
}

function setVolume(v) {
  volume = Math.max(0, Math.min(100, v));
  volTxt.textContent = volume + "%";
  volFill.style.width = volume + "%";
}

function openSafeUrl(label, url) {
  if (!isSafeUrl(url)) return;
  actionTxt.textContent = label + " -> " + url.replace("https://", "").split("/")[0];
  actionLink.href = url;
  actionLink.textContent = "Popup blocked? Allow pop-ups or tap here: " + url;
  actionLink.style.display = "block";
  const w = window.open("", "_blank");
  if (w) { w.opener = null; w.location.replace(url); actionLink.style.display = "none"; }
}

function takeSnapshot() {
  const snap = document.createElement("canvas");
  snap.width = canvas.width; snap.height = canvas.height;
  const sctx = snap.getContext("2d");
  sctx.save(); sctx.scale(-1, 1);
  sctx.drawImage(video, -snap.width, 0, snap.width, snap.height);
  sctx.restore();
  sctx.drawImage(canvas, 0, 0);
  const a = document.createElement("a");
  a.download = "gesture_snap.png"; a.href = snap.toDataURL("image/png"); a.click();
  actionTxt.textContent = "Saved Snapshot PNG";
}

function fireLeft(id) {
  const names = ["", "Thumbs Up", "Thumbs Down", "Index (Snapshot)", "Peace (Ping)", "3 Fingers", "Ring+Pinky", "Pinky (Reset)"];
  gestureTxt.textContent = "Left: " + (names[id] || id);
  if (id === 1) { setVolume(volume + 10); playBeep(660); actionTxt.textContent = "Volume +"; }
  else if (id === 2) { setVolume(volume - 10); playBeep(330); actionTxt.textContent = "Volume -"; }
  else if (id === 3) { takeSnapshot(); }
  else if (id === 4) { playBeep(520); actionTxt.textContent = "Audio Ping"; }
  else if (id === 7) { setVolume(60); actionTxt.textContent = "Volume Reset 60%"; }
}

function fireRight(id) {
  if (id === 7) {
    gestureTxt.textContent = "Right: All 5 Open";
    Object.values(rightMap).forEach(i => openSafeUrl(i.label, i.url));
    return;
  }
  const item = rightMap[id];
  if (item) {
    gestureTxt.textContent = item.label;
    openSafeUrl(item.label, item.url);
  }
}

function hold(hand, gid, now) {
  if (gid > 0) lastSeen[hand] = { gid, t: now };
  else if (now - lastSeen[hand].t < GRACE_MS) return 0;
  return wasm.update_hold(hand, gid, now, HOLD_MS);
}

function onResults(results) {
  if (!loopActive) return;
  canvas.width = video.videoWidth || 640;
  canvas.height = video.videoHeight || 480;
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const now = performance.now();
  fpsPill.textContent = "FPS: " + Math.round(1000 / Math.max(now - lastT, 1));
  lastT = now;

  let left = null, right = null;
  if (results.multiHandLandmarks && results.multiHandedness) {
    results.multiHandLandmarks.forEach((lms, i) => {
      const label = results.multiHandedness[i].label;
      if (label === "Left") left = lms; else right = lms;
      ctx.fillStyle = label === "Left" ? "#38bdf8" : "#22c55e";
      for (const p of lms) {
        ctx.beginPath();
        ctx.arc(p.x * canvas.width, p.y * canvas.height, 4, 0, Math.PI * 2);
        ctx.fill();
      }
    });
  }
  if (!wasm) return;

  const lStates = left ? fingerStates(left) : null;
  const isPalm = lStates && lStates.every(v => v === 1) ? 1 : 0;
  wasm.observe_palm(isPalm, now, HOLD_MS);
  const on = wasm.get_mode() === 1;
  modePill.textContent = on ? "MODE: ON" : "MODE: OFF";
  modePill.style.color = on ? "#4ade80" : "#f87171";

  if (!on || isPalm) return;

  if (left) {
    const up = left[4].y < left[2].y ? 1 : 0;
    const gid = wasm.classify_left(...lStates, up);
    const fired = hold(0, gid, now);
    if (fired > 0) fireLeft(fired);
  } else { hold(0, 0, now); }

  if (right) {
    const rStates = fingerStates(right);
    const gid = wasm.classify_right(...rStates);
    const fired = hold(1, gid, now);
    if (fired > 0) fireRight(fired);
  } else { hold(1, 0, now); }
}

toggleBtn.onclick = () => {
  if (!wasm) return;
  const next = wasm.get_mode() === 1 ? 0 : 1;
  wasm.set_mode(next);
  modePill.textContent = next ? "MODE: ON" : "MODE: OFF";
  modePill.style.color = next ? "#4ade80" : "#f87171";
};

// Voice Commands with isFinal + 1.5s cooldown (no duplicate 3-tab opens)
let rec = null, lastVoiceAt = 0;
voiceBtn.onclick = () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { voiceStatus.textContent = "Voice: Unsupported"; return; }
  if (rec) { rec.stop(); rec = null; voiceBtn.classList.remove("voice-on"); voiceStatus.textContent = "Voice: Off"; return; }
  rec = new SR();
  rec.continuous = true; rec.interimResults = false; rec.lang = "en-US";
  rec.onresult = (e) => {
    const res = e.results[e.results.length - 1];
    if (!res.isFinal) return;
    const now = Date.now();
    if (now - lastVoiceAt < 1500) return;
    lastVoiceAt = now;

    const cmd = res[0].transcript.toLowerCase().trim();
    voiceStatus.textContent = 'Voice: "' + cmd + '"';
    if (cmd.includes("switch on") || cmd.includes("turn on")) { wasm?.set_mode(1); }
    else if (cmd.includes("switch off") || cmd.includes("turn off")) { wasm?.set_mode(0); }
    else if (wasm?.get_mode() !== 1) { return; }
    else if (cmd.includes("volume up")) { fireLeft(1); }
    else if (cmd.includes("volume down")) { fireLeft(2); }
    else if (cmd.includes("snapshot") || cmd.includes("photo")) { takeSnapshot(); }
    else if (cmd.includes("open youtube")) { openSafeUrl("YouTube", rightMap[4].url); }
    else if (cmd.includes("open whatsapp")) { openSafeUrl("WhatsApp", rightMap[3].url); }
    else if (cmd.includes("open spotify")) { openSafeUrl("Spotify", rightMap[5].url); }
    else if (cmd.includes("open google")) { openSafeUrl("Google", rightMap[1].url); }
    else if (cmd.includes("open discord")) { openSafeUrl("Discord", rightMap[6].url); }
  };
  rec.onerror = (e) => {
    if (["not-allowed", "service-not-allowed", "audio-capture"].includes(e.error)) {
      rec = null; voiceBtn.classList.remove("voice-on"); voiceStatus.textContent = "Voice: " + e.error;
    }
  };
  rec.onend = () => { if (rec) rec.start(); };
  rec.start();
  voiceBtn.classList.add("voice-on");
  voiceStatus.textContent = "Voice: Listening...";
};

function stopCamera() {
  session++;
  loopActive = false;
  camStream?.getTracks().forEach(t => t.stop());
  camStream = null;
  video.srcObject = null;
  wasm?.set_mode(0);
  modePill.textContent = "MODE: OFF";
  modePill.style.color = "#f87171";
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  startBtn.textContent = "Start Camera";
  fpsPill.textContent = "FPS: --";
}

startBtn.onclick = async () => {
  if (camStream) return stopCamera();
  startBtn.disabled = true;
  try {
    camStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
      audio: false
    });
    video.srcObject = camStream;
    startBtn.textContent = "Stop Camera";
    if (!handsObj) {
      handsObj = new Hands({ locateFile: f => `https://cdn.jsdelivr.net/npm/@mediapipe/hands@0.4.1675469240/${f}` });
      handsObj.setOptions({
        selfieMode: true,
        maxNumHands: 2,
        modelComplexity: 0,
        minDetectionConfidence: 0.7,
        minTrackingConfidence: 0.6
      });
      handsObj.onResults(onResults);
    }
    loopActive = true;
    const mine = ++session;
    async function loop() {
      if (mine !== session) return;
      try {
        if (video.readyState >= 2) await handsObj.send({ image: video });
      } catch (e) {
        actionTxt.textContent = "Tracking error: " + e.message;
        return stopCamera();
      }
      requestAnimationFrame(loop);
    }
    loop();
  } catch (e) {
    stopCamera();
    actionTxt.textContent = "Camera error: " + e.name;
  } finally {
    startBtn.disabled = false;
  }
};

renderMapper();
loadWasm();