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

let wasm = null;
let volume = 60;
let lastT = performance.now();
let camStream = null; let handsObj = null; let loopActive = false;
const HOLD_MS = 350;

const DEFAULT_RIGHT_MAP = {
  1: { label: "R: Thumb", url: "https://www.google.com" },
  2: { label: "R: Thumb+Pinky", url: "https://chat.openai.com" },
  3: { label: "R: Index", url: "https://web.whatsapp.com" },
  4: { label: "R: Middle", url: "https://www.youtube.com" },
  5: { label: "R: Ring+Pinky", url: "https://open.spotify.com" },
  6: { label: "R: Pinky", url: "https://discord.com/app" },
};

let rightMap = JSON.parse(localStorage.getItem("gc_right_map") || "null") || structuredClone(DEFAULT_RIGHT_MAP);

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
      rightMap[id].url = inp.value.trim();
      localStorage.setItem("gc_right_map", JSON.stringify(rightMap));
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
  return [thumbOpen ? 1 : 0, ...tips.map((t, i) => (lms[t].y < lms[pips[i]].y - 0.02 ? 1 : 0))];
}

function playBeep(freq = 520) {
  try {
    const ac = new (window.AudioContext || window.webkitAudioContext)();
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
  if (!url) return;
  actionTxt.textContent = label + " -> " + url.replace("https://", "").split("/")[0];
  actionLink.href = url;
  actionLink.textContent = "Popup blocked? Allow pop-ups or tap here: " + url;
  actionLink.style.display = "block";
  const w = window.open(url, "_blank");
  if (w) actionLink.style.display = "none";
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
    openSafeUrl("All Apps", rightMap[4].url);
    return;
  }
  const item = rightMap[id];
  if (item) {
    gestureTxt.textContent = item.label;
    openSafeUrl(item.label, item.url);
  }
}

function onResults(results) {
  canvas.width = video.videoWidth || 640;
  canvas.height = video.videoHeight || 480;
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const now = performance.now();
  fpsPill.textContent = "FPS: " + Math.round(1000 / Math.max(now - lastT, 1));
  lastT = now;

  let left = null, right = null;
  if (results.multiHandLandmarks && results.multiHandedness) {
    results.multiHandLandmarks.forEach((lms, i) => {
      // With selfieMode: true, MediaPipe returns true anatomical Left / Right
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
    const fired = wasm.update_hold(0, gid, now, HOLD_MS);
    if (fired > 0) fireLeft(fired);
  } else { wasm.update_hold(0, 0, now, HOLD_MS); }

  if (right) {
    const rStates = fingerStates(right);
    const gid = wasm.classify_right(...rStates);
    const fired = wasm.update_hold(1, gid, now, HOLD_MS);
    if (fired > 0) fireRight(fired);
  } else { wasm.update_hold(1, 0, now, HOLD_MS); }
}

toggleBtn.onclick = () => {
  if (!wasm) return;
  const next = wasm.get_mode() === 1 ? 0 : 1;
  wasm.set_mode(next);
  modePill.textContent = next ? "MODE: ON" : "MODE: OFF";
  modePill.style.color = next ? "#4ade80" : "#f87171";
};

// Voice Commands (Web Speech API)
let rec = null;
voiceBtn.onclick = () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { voiceStatus.textContent = "Voice: Unsupported"; return; }
  if (rec) { rec.stop(); rec = null; voiceBtn.classList.remove("voice-on"); voiceStatus.textContent = "Voice: Off"; return; }
  rec = new SR();
  rec.continuous = true; rec.lang = "en-US";
  rec.onresult = (e) => {
    const cmd = e.results[e.results.length - 1][0].transcript.toLowerCase();
    voiceStatus.textContent = 'Voice: "' + cmd.trim() + '"';
    if (cmd.includes("switch on") || cmd.includes("turn on")) { wasm?.set_mode(1); }
    else if (cmd.includes("switch off") || cmd.includes("turn off")) { wasm?.set_mode(0); }
    else if (cmd.includes("volume up")) { fireLeft(1); }
    else if (cmd.includes("volume down")) { fireLeft(2); }
    else if (cmd.includes("snapshot") || cmd.includes("photo")) { takeSnapshot(); }
    else if (cmd.includes("youtube")) { openSafeUrl("YouTube", "https://www.youtube.com"); }
    else if (cmd.includes("whatsapp")) { openSafeUrl("WhatsApp", "https://web.whatsapp.com"); }
    else if (cmd.includes("spotify")) { openSafeUrl("Spotify", "https://open.spotify.com"); }
    else if (cmd.includes("google")) { openSafeUrl("Google", "https://www.google.com"); }
    else if (cmd.includes("discord")) { openSafeUrl("Discord", "https://discord.com/app"); }
  };
  rec.onend = () => { if (rec) rec.start(); };
  rec.start();
  voiceBtn.classList.add("voice-on");
  voiceStatus.textContent = "Voice: Listening...";
};

const startBtn = document.getElementById("startBtn");
startBtn.onclick = async () => {
  if (camStream) {
    loopActive = false;
    camStream.getTracks().forEach(t => t.stop());
    camStream = null;
    video.srcObject = null;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    startBtn.textContent = "Start Camera";
    fpsPill.textContent = "FPS: --";
    return;
  }
  camStream = await navigator.mediaDevices.getUserMedia({
    video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
    audio: false
  });
  video.srcObject = camStream;
  startBtn.textContent = "Stop Camera";
  if (!handsObj) {
    handsObj = new Hands({ locateFile: f => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${f}` });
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
  async function loop() {
    if (!loopActive) return;
    if (video.readyState >= 2) await handsObj.send({ image: video });
    requestAnimationFrame(loop);
  }
  loop();
};

renderMapper();
loadWasm();