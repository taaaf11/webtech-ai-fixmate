# ============================================================
#  ai_rules.py — the KNOWLEDGE BASE of the FixMate AI
#
#  This file is data only: no logic, no functions except one tiny
#  helper. The "thinking" happens in app.py (the inference engine).
#
#  A rule looks like this:
#      {"when": {"filter_dirty": "yes"}, "problem": "...", "solution": "..."}
#  meaning: IF the customer answered "yes" to every question inside
#  "when", THEN this is the problem and this is the solution.
# ============================================================

CATEGORIES = [
    {"key": "ac", "label": "AC / Cooling"},
    {"key": "electrician", "label": "Electrical"},
    {"key": "plumber", "label": "Plumbing"},
]

# Words that tell us which category a written complaint belongs to.
KEYWORDS = {
    "ac": ["ac", "a.c", "cooling", "cool", "air condition", "compressor", "gas", "split"],
    "electrician": ["electric", "power", "light", "switch", "wire", "socket", "spark", "breaker", "fan"],
    "plumber": ["water", "tap", "leak", "drain", "pipe", "toilet", "geyser", "basin", "flush"],
}

QUESTIONS = {
    "ac": [
        {"id": "filter_dirty", "text": "Is the AC filter dirty or covered with dust?"},
        {"id": "airflow_weak", "text": "Is the airflow from the indoor unit weak?"},
        {"id": "ice_on_pipes", "text": "Is there ice or frost on the copper pipes?"},
        {"id": "outdoor_fan_stopped", "text": "Is the outdoor unit's fan not spinning?"},
        {"id": "unusual_noise", "text": "Is the AC making unusual noise or vibration?"},
    ],
    "electrician": [
        {"id": "spark_or_smell", "text": "Do you see sparks or smell something burning?"},
        {"id": "no_power_anywhere", "text": "Is the whole room without power, not just one socket?"},
        {"id": "breaker_tripped", "text": "Is the breaker (MCB) in the switch box switched down?"},
        {"id": "single_socket_dead", "text": "Is only one socket not working?"},
        {"id": "lights_flicker", "text": "Do the lights flicker or dim when appliances run?"},
    ],
    "plumber": [
        {"id": "water_under_sink", "text": "Is water pooling under the sink or in a cabinet?"},
        {"id": "no_water_any_tap", "text": "Is there no water from any tap in the house?"},
        {"id": "toilet_overflow", "text": "Is the toilet overflowing, or is water not stopping?"},
        {"id": "drain_slow", "text": "Is a drain emptying slowly or making a gurgling sound?"},
        {"id": "hot_water_low", "text": "Is only the hot water pressure low?"},
    ],
}

RULES = {
    "ac": [
        {
            "when": {"ice_on_pipes": "yes", "airflow_weak": "yes"},
            "problem": "Low refrigerant (gas) — the coil is freezing.",
            "solution": "Switch the AC off and let the ice melt completely. Do not run it until then. This needs a technician to check for a gas leak and refill the gas.",
        },
        {
            "when": {"filter_dirty": "yes", "airflow_weak": "yes"},
            "problem": "A dirty filter is blocking the airflow.",
            "solution": "Take the filter out, wash it with water, dry it fully in the shade, and put it back. Run the AC for 20 minutes and check again.",
        },
        {
            "when": {"outdoor_fan_stopped": "yes"},
            "problem": "The outdoor unit's fan is not running (usually a capacitor or fan motor fault).",
            "solution": "Switch the AC off from the breaker. Do not open the outdoor unit yourself. Book an AC technician.",
        },
        {
            "when": {"unusual_noise": "yes", "filter_dirty": "yes"},
            "problem": "Loose fan blade or debris inside the indoor unit.",
            "solution": "Clean the filter first and remove anything stuck in the vents. If the noise continues, book a technician.",
        },
        {
            "when": {"unusual_noise": "yes"},
            "problem": "Loose part or debris in the unit.",
            "solution": "Note where the sound comes from. If it is a rattling or grinding sound, book an AC technician.",
        },
        {
            "when": {"airflow_weak": "yes"},
            "problem": "Weak airflow — the indoor coil is probably blocked with dust.",
            "solution": "Clean the filter and the front grill. If airflow is still weak, the coil needs a professional wash.",
        },
        {
            "when": {"filter_dirty": "yes"},
            "problem": "Dirty filter reducing cooling.",
            "solution": "Wash and dry the filter, then run the AC for 20 minutes.",
        },
    ],
    "electrician": [
        {
            "when": {"spark_or_smell": "yes"},
            "problem": "DANGER: sparking or burning smell — a loose or overloaded connection.",
            "solution": "Switch off the main breaker immediately. Do not touch the socket or use water. Do not turn it back on. Book an electrician now.",
        },
        {
            "when": {"no_power_anywhere": "yes", "breaker_tripped": "yes"},
            "problem": "A tripped breaker has cut off the whole room.",
            "solution": "Switch off the heavy appliances, push the breaker back up once. If it trips again, stop and book an electrician — something is shorting.",
        },
        {
            "when": {"single_socket_dead": "yes"},
            "problem": "One socket has a loose wire or a burnt contact.",
            "solution": "Do not keep plugging things in. Test with another appliance. If it stays dead, book an electrician to replace the socket.",
        },
        {
            "when": {"lights_flicker": "yes"},
            "problem": "Loose connection or an overloaded circuit.",
            "solution": "Turn off the biggest appliances and see if the flicker stops. If it continues, book an electrician to check the wiring.",
        },
        {
            "when": {"breaker_tripped": "yes"},
            "problem": "The breaker has tripped.",
            "solution": "Unplug heavy appliances, reset the breaker once. If it trips again, book an electrician.",
        },
    ],
    "plumber": [
        {
            "when": {"water_under_sink": "yes"},
            "problem": "Leaking pipe joint under the sink.",
            "solution": "Close the water valve under the sink, put a bucket under the leak, and dry the area. Book a plumber.",
        },
        {
            "when": {"toilet_overflow": "yes"},
            "problem": "The toilet's float valve is stuck, so water keeps running.",
            "solution": "Close the small angle valve behind the toilet. Do not flush again. Book a plumber.",
        },
        {
            "when": {"no_water_any_tap": "yes"},
            "problem": "No water supply at all — a cut in the line or the motor is off.",
            "solution": "Ask a neighbour if they have water. Check the main valve and the water motor. If the supply is fine at their side, book a plumber.",
        },
        {
            "when": {"drain_slow": "yes"},
            "problem": "Partial blockage in the drain pipe.",
            "solution": "Pour a bucket of hot water slowly, then use a plunger. Do not pour acid. If it does not clear, book a plumber.",
        },
        {
            "when": {"hot_water_low": "yes"},
            "problem": "Blocked or scaled inlet of the geyser.",
            "solution": "Check that the geyser's valve is fully open. If the pressure stays low, the inlet needs cleaning — book a plumber.",
        },
    ],
}

# Used when no rule matches at all.
FALLBACK = {
    "ac": {
        "problem": "No single obvious cause was found from your answers.",
        "solution": "Clean the filter, check the remote's mode is COOL and the temperature is low, then book an AC technician for a full service.",
    },
    "electrician": {
        "problem": "No single obvious cause was found from your answers.",
        "solution": "Switch off that circuit's breaker, then book an electrician to inspect the wiring.",
    },
    "plumber": {
        "problem": "No single obvious cause was found from your answers.",
        "solution": "Close the nearest valve, dry the area, and book a plumber to inspect the line.",
    },
}


def detect_category(text):
    """Guess the category from the words in a written complaint."""
    text = (text or "").lower()
    for key, words in KEYWORDS.items():
        for word in words:
            if word in text:
                return key
    return None
