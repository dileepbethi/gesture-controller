use core::sync::atomic::{AtomicBool, AtomicI32, Ordering};

// Mode: 0 = OFF, 1 = ON
static MODE: AtomicI32 = AtomicI32::new(0);
static TOGGLE_ARMED: AtomicBool = AtomicBool::new(true);
static mut PALM_HOLD_SINCE: f64 = -1.0;

// Hold trackers for Left (0) and Right (1)
static mut HOLD_CANDIDATE: [i32; 2] = [0, 0];
static mut HOLD_SINCE: [f64; 2] = [-1.0, -1.0];
static mut HOLD_FIRED: [bool; 2] = [false, false];

#[no_mangle]
pub extern "C" fn reset_engine() {
    MODE.store(0, Ordering::SeqCst);
    TOGGLE_ARMED.store(true, Ordering::SeqCst);
    unsafe {
        PALM_HOLD_SINCE = -1.0;
        HOLD_CANDIDATE = [0, 0];
        HOLD_SINCE = [-1.0, -1.0];
        HOLD_FIRED = [false, false];
    }
}

#[no_mangle]
pub extern "C" fn get_mode() -> i32 {
    MODE.load(Ordering::SeqCst)
}

#[no_mangle]
pub extern "C" fn set_mode(mode: i32) {
    let m = if mode != 0 { 1 } else { 0 };
    MODE.store(m, Ordering::SeqCst);
    TOGGLE_ARMED.store(true, Ordering::SeqCst);
    unsafe {
        PALM_HOLD_SINCE = -1.0;
        HOLD_CANDIDATE = [0, 0];
        HOLD_SINCE = [-1.0, -1.0];
        HOLD_FIRED = [false, false];
    }
}

/// Returns 1 if mode toggled on this frame, else 0.
#[no_mangle]
pub extern "C" fn observe_palm(is_palm: i32, now_ms: f64, hold_ms: f64) -> i32 {
    unsafe {
        if is_palm == 0 {
            PALM_HOLD_SINCE = -1.0;
            TOGGLE_ARMED.store(true, Ordering::SeqCst);
            return 0;
        }
        if !TOGGLE_ARMED.load(Ordering::SeqCst) {
            return 0;
        }
        if PALM_HOLD_SINCE < 0.0 {
            PALM_HOLD_SINCE = now_ms;
            return 0;
        }
        if now_ms - PALM_HOLD_SINCE >= hold_ms {
            let next = if MODE.load(Ordering::SeqCst) == 0 { 1 } else { 0 };
            MODE.store(next, Ordering::SeqCst);
            TOGGLE_ARMED.store(false, Ordering::SeqCst);
            PALM_HOLD_SINCE = -1.0;
            HOLD_CANDIDATE = [0, 0];
            HOLD_SINCE = [-1.0, -1.0];
            HOLD_FIRED = [false, false];
            return 1;
        }
        0
    }
}

#[no_mangle]
pub extern "C" fn get_palm_progress(now_ms: f64, hold_ms: f64) -> f64 {
    unsafe {
        if PALM_HOLD_SINCE < 0.0 || hold_ms <= 0.0 {
            return 0.0;
        }
        let p = (now_ms - PALM_HOLD_SINCE) / hold_ms;
        if p > 1.0 { 1.0 } else if p < 0.0 { 0.0 } else { p }
    }
}

/// Left hand gesture IDs:
/// 0=None, 1=ThumbsUp, 2=ThumbsDown, 3=IndexOnly, 4=Peace, 5=ThreeFingers, 6=RingPinky, 7=PinkyOnly
#[no_mangle]
pub extern "C" fn classify_left(
    thumb: i32, index: i32, middle: i32, ring: i32, pinky: i32, thumb_up: i32
) -> i32 {
    match (thumb, index, middle, ring, pinky) {
        (1, 0, 0, 0, 0) => if thumb_up != 0 { 1 } else { 2 },
        (0, 1, 0, 0, 0) => 3,
        (0, 1, 1, 0, 0) => 4,
        (0, 0, 1, 1, 1) => 5,
        (0, 0, 0, 1, 1) => 6,
        (0, 0, 0, 0, 1) => 7,
        _ => 0,
    }
}

/// Right hand gesture IDs:
/// 0=None, 1=ThumbOnly, 2=ThumbPinky, 3=IndexOnly, 4=MiddleOnly, 5=RingPinky, 6=PinkyOnly, 7=OpenAll
#[no_mangle]
pub extern "C" fn classify_right(
    thumb: i32, index: i32, middle: i32, ring: i32, pinky: i32
) -> i32 {
    match (thumb, index, middle, ring, pinky) {
        (1, 0, 0, 0, 0) => 1,
        (1, 0, 0, 0, 1) => 2,
        (0, 1, 0, 0, 0) => 3,
        (0, 0, 1, 0, 0) => 4,
        (0, 0, 0, 1, 1) => 5,
        (0, 0, 0, 0, 1) => 6,
        (1, 1, 1, 1, 1) => 7,
        _ => 0,
    }
}

/// hand: 0=Left, 1=Right. Returns gesture_id once hold_ms completes, else 0.
#[no_mangle]
pub extern "C" fn update_hold(hand: i32, gesture_id: i32, now_ms: f64, hold_ms: f64) -> i32 {
    let h = if hand == 0 { 0 } else { 1 };
    unsafe {
        if gesture_id <= 0 {
            HOLD_CANDIDATE[h] = 0;
            HOLD_SINCE[h] = -1.0;
            HOLD_FIRED[h] = false;
            return 0;
        }
        if gesture_id != HOLD_CANDIDATE[h] {
            HOLD_CANDIDATE[h] = gesture_id;
            HOLD_SINCE[h] = now_ms;
            HOLD_FIRED[h] = false;
            return 0;
        }
        if HOLD_FIRED[h] {
            return 0;
        }
        if now_ms - HOLD_SINCE[h] >= hold_ms {
            HOLD_FIRED[h] = true;
            return gesture_id;
        }
        0
    }
}

#[no_mangle]
pub extern "C" fn get_hold_progress(hand: i32, now_ms: f64, hold_ms: f64) -> f64 {
    let h = if hand == 0 { 0 } else { 1 };
    unsafe {
        if HOLD_CANDIDATE[h] <= 0 || HOLD_SINCE[h] < 0.0 || hold_ms <= 0.0 {
            return 0.0;
        }
        let p = (now_ms - HOLD_SINCE[h]) / hold_ms;
        if p > 1.0 { 1.0 } else if p < 0.0 { 0.0 } else { p }
    }
}
