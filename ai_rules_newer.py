"""
FixMate troubleshooting knowledge base.

This module stores the 66 scenario records supplied for the project:
22 AC, 22 electrical, and 22 plumbing scenarios.

Important:
- A "likely cause" is a possibility, not a confirmed diagnosis.
- Emergency scenarios override normal matching and must skip follow-up questions.
- The English complaint field is a translation of the example complaint, not a
  replacement for the original. This helps future multilingual/LLM pipelines.
- Do not let an LLM invent a repair or bypass the safety rules in this file.
"""

from __future__ import annotations

import re
from typing import Any

CATEGORIES = {
    "ac": "AC / Cooling",
    "electrician": "Electrical",
    "plumber": "Plumbing",
}

CATEGORY_KEYWORDS = {
    "ac": (
        "ac", "air conditioner", "air conditioning", "cooling", "inverter",
        "compressor", "refrigerant", "indoor unit", "outdoor unit", "airflow",
    ),
    "electrician": (
        "electric", "electricity", "socket", "switchboard", "breaker", "mcb",
        "wiring", "wire", "sparks", "spark", "shock", "earthing", "fan",
        "ups", "generator", "geyser", "voltage", "lights", "bulb",
    ),
    "plumber": (
        "plumb", "tap", "faucet", "pipe", "drain", "water", "leak", "motor",
        "pump", "tank", "commode", "toilet", "geyser", "sewer", "sink",
    ),
}

# Reusable question bank. Keep IDs stable: the frontend and future pipelines
# should refer to IDs, not question wording.
QUESTIONS = {
    "shared_when_started": {
        "id": "shared_when_started",
        "text": "When did the problem start?",
        "type": "single",
        "options": ["suddenly", "gradually", "after_installation_or_repair", "not_sure"],
    },
    "shared_happens_always": {
        "id": "shared_happens_always",
        "text": "Does it happen every time?",
        "type": "single",
        "options": ["always", "sometimes", "only_under_specific_conditions", "not_sure"],
    },
    "shared_other_areas": {
        "id": "shared_other_areas",
        "text": "Are other rooms or appliances affected too?",
        "type": "single",
        "options": ["yes", "no", "not_sure"],
    },
    "ac_airflow": {
        "id": "ac_airflow",
        "text": "How is the air coming from the AC?",
        "type": "single",
        "options": ["normal", "weak", "almost_no_air", "not_sure"],
    },
    "ac_ice": {
        "id": "ac_ice",
        "text": "Can you see ice or frost on the indoor coil or copper pipes?",
        "type": "single",
        "options": ["yes", "no", "not_sure"],
    },
    "ac_water_location": {
        "id": "ac_water_location",
        "text": "Where do you see the water?",
        "type": "single",
        "options": ["indoor_unit", "under_outdoor_unit", "wall_or_ceiling", "other", "not_sure"],
    },
    "ac_outdoor_fan": {
        "id": "ac_outdoor_fan",
        "text": "Is the outdoor unit fan spinning?",
        "type": "single",
        "options": ["yes", "no", "not_sure"],
    },
    "ac_smell": {
        "id": "ac_smell",
        "text": "What kind of smell do you notice?",
        "type": "single",
        "options": ["musty_or_damp", "burning_or_electrical", "rotten_or_foul", "none", "not_sure"],
    },
    "ac_error_code": {
        "id": "ac_error_code",
        "text": "Is an error code displayed? If yes, note the exact code and AC model.",
        "type": "text",
    },
    "electrical_safety_sign": {
        "id": "electrical_safety_sign",
        "text": "Have you noticed sparks, smoke, a burning smell, exposed wires, or an electric shock?",
        "type": "single",
        "options": ["sparks", "smoke", "burning_smell", "exposed_wires", "electric_shock", "none", "not_sure"],
    },
    "electrical_scope": {
        "id": "electrical_scope",
        "text": "How much of the home has lost power?",
        "type": "single",
        "options": ["one_socket", "one_room", "whole_home", "only_ups_circuits", "not_sure"],
    },
    "electrical_breaker": {
        "id": "electrical_breaker",
        "text": "What happens to the breaker (MCB)?",
        "type": "single",
        "options": ["trips_once", "trips_repeatedly", "trips_with_one_appliance", "does_not_trip", "not_sure"],
    },
    "electrical_trigger": {
        "id": "electrical_trigger",
        "text": "When does the electrical problem occur?",
        "type": "single",
        "options": ["when_one_appliance_starts", "during_rain", "during_low_voltage", "when_multiple_loads_run", "randomly", "not_sure"],
    },
    "plumbing_location": {
        "id": "plumbing_location",
        "text": "Where is the water or drainage problem?",
        "type": "single",
        "options": ["tap", "under_sink", "bathroom_floor_drain", "toilet", "ceiling_or_wall", "water_tank", "pump_or_motor", "other", "not_sure"],
    },
    "plumbing_flow": {
        "id": "plumbing_flow",
        "text": "What is happening to the water flow?",
        "type": "single",
        "options": ["no_water", "weak_flow", "slow_drain", "overflow", "leak_or_drip", "normal", "not_sure"],
    },
    "plumbing_smell": {
        "id": "plumbing_smell",
        "text": "Do you smell gas or sewer odour?",
        "type": "single",
        "options": ["gas_smell", "sewer_smell", "none", "not_sure"],
    },
}

# Each tuple:
# id, problem, example complaint (original), English translation,
# key symptoms, likely cause, what to do, professional help, urgency,
# keywords used for conservative text candidate retrieval.
#
# The English translation preserves the meaning of the original complaint.
# For complaints already written in English, the translation is unchanged.
_RAW_SCENARIOS = [
    # AC / Cooling (22)
    ("ac_001","Weak airflow","AC chal rahi hai but kam air aa raha hai, room thanda nahi hota even after hours.","The AC is running, but very little air is coming out; the room still does not get cold even after hours.","Little air even on high fan speed; dusty filter","Dirty filter","Remove the filter, wash it, let it dry completely, and refit it.","No","low","weak airflow little air dirty filter"),
    ("ac_002","Ice on indoor coil","There's ice on the copper pipes near the indoor unit and airflow almost stops.","There's ice on the copper pipes near the indoor unit, and the airflow almost stops.","Frost on coil or pipe; weak air; later dripping","Low airflow or low refrigerant","Turn off cooling for 30–60 minutes to let the ice melt; clean the filter. If ice returns, call a technician who can check pressures with gauges.","If ice returns","medium","ice frost copper pipes weak airflow"),
    ("ac_003","Cooling slowly declining","Last year it froze the room; this year it barely cools after hours of running.","Last year it cooled the room very well; this year it barely cools even after running for hours.","Gradual decline over weeks; longer running time; outdoor pipe less cold","Possible refrigerant leak","A technician should check the system with gauges and repair any leak. Do not accept a gas top-up without finding and repairing the leak.","Yes","medium","cooling declining refrigerant leak"),
    ("ac_004","Outdoor fan not spinning","The outside unit hums but its fan doesn't move; no cooling inside.","The outdoor unit hums, but its fan does not spin, and there is no cooling indoors.","Outdoor fan stationary; indoor blower works","Fan motor or its capacitor","Stop the AC. Do not open the outdoor unit.","Yes","medium","outdoor fan not spinning hum"),
    ("ac_005","Compressor won't start","The AC clicks every few seconds but never starts; sometimes the breaker trips.","The AC clicks every few seconds but never starts; sometimes the breaker trips.","Repeated clicking; no cold air","Capacitor or compressor fault","Stop trying to restart it. Repeated attempts can damage the compressor.","Yes","high","compressor clicking won't start breaker"),
    ("ac_006","Breaker trips at AC startup","Jaise hi AC on karta hoon, MCB gira deta hai.","As soon as I turn on the AC, the MCB trips.","MCB trips seconds after switch-on; other loads are fine","High starting current, possibly due to a weak capacitor, failing compressor, or weak breaker or wiring","Do not keep resetting the breaker. Contact an electrician or qualified AC technician.","Yes","high","ac startup breaker trips mcb"),
    ("ac_007","AC stops after a few minutes","It cools for 5–10 minutes, then shuts off, then repeats.","It cools for 5–10 minutes, then shuts off, and the cycle repeats.","Early cut-off; outdoor unit very hot; debris around it","Dirty outdoor coil or blocked airflow causing overheating protection","Clear loose leaves and dust around the unit without opening it. Do not block ventilation. Arrange professional condenser-coil cleaning if needed.","Yes (cleaning)","medium","ac stops few minutes outdoor hot"),
    ("ac_008","Water dripping from indoor unit","Pani tapak raha hai from the indoor unit onto the wall.","Water is dripping from the indoor unit onto the wall.","Water at indoor unit; damp wall; drain pipe end dry","Clogged condensate drain pipe","Check the visible drain pipe for kinks or an obvious blockage at its outlet. If the blockage is not easily accessible, call a technician; do not dismantle the unit.","Sometimes","medium","indoor ac water dripping drain"),
    ("ac_009","Musty smell","When the AC starts the room smells like a wet old jhaan.","When the AC starts, the room smells damp and musty, like an old wet cloth.","Smell only when AC is on; grey film on filter or coil","Mold and dust on filter and coil","Wash and dry the removable filter. If the smell remains, arrange professional coil cleaning.","If it persists","low","musty damp smell mold filter"),
    ("ac_010","AC completely dead","No display, no beep, remote does nothing.","There is no display or beep, and the remote does nothing.","No LED or display; possibly dead socket too","Power not reaching the unit","If there are no signs of electrical damage, check the labelled MCB, test the socket with a safe known-working device, and replace remote batteries. Stop if you notice heat, smell, sparks, or damage.","No (basic checks only)","low","ac dead no display no power"),
    ("ac_011","Remote works only up close","Remote sirf saamne khare ho kar chalta hai, new batteries lagay hain.","The remote only works when I stand directly in front of the AC, even with new batteries.","Weak response beyond 1–2 metres","IR receiver or display-board fault","A technician can check or replace the receiver board. Use the unit's manual buttons meanwhile, if available.","Yes","low","remote works close infrared receiver"),
    ("ac_012","Error code on display","The inverter AC shows an error code and stops cooling.","The inverter AC displays an error code and stops cooling.","Blinking code such as E5; meaning depends on model","Manufacturer-specific fault code","Note the exact code and AC model. Check the manufacturer's manual or contact authorised service; do not guess what the code means.","Yes","medium","error code inverter ac"),
    ("ac_013","Runs all day, never cools","Poora din chalti hai but room garam hi rehta hai.","It runs all day, but the room stays hot.","Long run time; mild air; sun-facing windows; large room","Undersized AC, poor insulation, or high heat load; not necessarily a fault","Close curtains, seal obvious door gaps, and compare room size with the AC's capacity. Ask a technician if sizing is unclear.","Depends","low","runs all day room not cool undersized"),
    ("ac_014","Outdoor unit vibrating loudly","The outdoor unit rattles on its bracket; neighbours can hear it.","The outdoor unit rattles on its bracket, and the noise is loud enough for neighbours to hear.","Visible shaking; loose bolts; noise changes with fan speed","Loose bracket bolts, fan hitting guard, or debris or a nest inside","Stop using it if it is shaking severely. A technician must secure the unit and inspect it; a loose outdoor unit can fall.","Yes","medium","outdoor unit vibration rattling bracket"),
    ("ac_015","Squealing from indoor unit","Sharp squeeking sound from the indoor unit whenever the fan runs.","A sharp squeaking sound comes from the indoor unit whenever its fan runs.","Noise at different fan speeds; airflow may be normal or weak","Blower wheel rubbing or dry fan-motor bearing","Have a technician inspect and clean or repair the blower and motor. Do not insert anything into the moving fan.","Yes","medium","indoor unit squeaking squealing fan"),
    ("ac_016","Misbehaves during low voltage","Shaam ko voltage girne par AC band ho jati hai; fans bhi dim hote hain.","In the evening, the AC shuts down when the voltage drops, and the fans also become dim.","Restarts or protection trips during voltage dips; other appliances dim","Low mains voltage","Have an electrician check the supply and connections. Use only a correctly rated stabilizer if recommended for the AC; report persistent supply problems to the electricity provider.","Sometimes","medium","low voltage ac shuts down fans dim"),
    ("ac_017","Water pooling under outdoor unit","There's always a water patch under the outdoor unit on the roof.","There is always a patch of water under the outdoor unit on the roof.","Steady drip from a small pipe; cooling normal","Normal condensate; reassurance case","This can be normal condensate. Route the drain pipe towards a suitable drain so it does not dampen the wall or roof.","No","low","water pooling under outdoor unit condensate"),
    ("ac_018","Burning smell from AC","There's a burning smell from the AC; maine foran band kar diya.","There is a burning smell coming from the AC; I switched it off immediately.","Burning odour; possibly faint smoke","Electrical fault inside the unit","Switch off the AC at its MCB if you can do so without approaching smoke, sparks, heat, or danger. Do not run it again. Keep away and call qualified help.","Yes","emergency","burning smell smoke ac"),
    ("ac_019","Sparks/smoke from outdoor unit","I saw sparks and smoke from the outdoor unit.","I saw sparks and smoke coming from the outdoor unit.","Sparks; smoke; burnt smell","Serious electrical fault","Keep everyone away. Switch off the relevant breaker only if it is safely accessible without approaching the hazard. Do not touch the unit; call emergency electrical or authorised service help.","Yes","emergency","sparks smoke outdoor unit"),
    ("ac_020","New AC never cooled well","The AC is new this season and has never cooled properly.","The AC was installed this season, but it has never cooled properly.","Weak cooling since day one","Possible installation fault, such as leaking flare joints or incorrect evacuation","Raise a warranty complaint with the installer or brand service. Do not accept a simple gas top-up without proper leak and installation checks.","Yes (installer)","medium","new ac never cooled installation"),
    ("ac_021","Old window AC cooling poorly","Our old window AC runs but the room stays warm.","Our old window AC runs, but the room remains warm.","Weak cold air; heavy dust on rear coils","Dirty coils on both sides","Wash the accessible front filter. Have a technician clean the rear coil; do not reach into electrical or moving parts.","Yes (rear coil)","low","window ac cooling poorly dirty coils"),
    ("ac_022","Foul rotten smell from AC","Jab AC chalti hai to bohut buri badboo aati hai, like something died inside.","When the AC runs, there is a very foul smell, as if something has died inside.","Strong foul odour; worse at startup; possibly flies","Dead pest inside the unit or drain","Turn the AC off if the smell is strong or unexplained. Have a technician open and clean the unit and drain; do not dismantle it yourself.","Yes","low","rotten foul smell dead pest ac"),

    # Electrical (22)
    ("el_001","Breaker trips with one appliance","Whenever I switch on the iron, the breaker trips in seconds.","Whenever I switch on the iron, the breaker trips within seconds.","Trips with one appliance; circuit is fine without it","Faulty appliance or appliance-related overload","Stop using that appliance. Do not test it on another circuit if there are sparks, heat, burning smell, shock, visible damage, or repeated trips. Have the appliance and circuit checked.","If wiring is suspected","medium","breaker trips one appliance iron"),
    ("el_002","Same breaker trips repeatedly","Drawing room ka breaker aaj teen dafa gira; I keep resetting it.","The drawing-room breaker has tripped three times today, and I keep resetting it.","Repeated trips; no single obvious cause","Possible short circuit or worn wiring","Stop resetting it. If safe, switch off and unplug ordinary loads without touching damaged or hot equipment. If it still trips, keep the circuit off and call an electrician the same day.","Yes","high","same breaker trips repeatedly"),
    ("el_003","Sparks from a socket","The socket sparked with a bang when I plugged in the charger.","The socket sparked with a bang when I plugged in the charger.","Flash or pop at socket; black marks","Loose or arcing socket connection","Stop using the socket. Switch off its MCB only if safely accessible; do not touch the socket or plug. Arrange urgent electrician service.","Yes","emergency","socket sparks bang black marks"),
    ("el_004","Burning smell from switchboard","Burning plastic smell aa rahi hai near the lounge switchboard.","There is a burning-plastic smell near the lounge switchboard.","Burning odour; warm plate; flickering on that circuit","Overheating connection inside the box","Switch off the area's MCB only if safely accessible. Do not open the panel or touch the switchboard. Keep away and call an electrician urgently.","Yes","emergency","burning plastic smell switchboard"),
    ("el_005","Lights dim when fridge/AC starts","Whenever the fridge starts, tube lights dip for a second.","Whenever the fridge starts, the tube lights dim for a second.","Brief dimming at motor start; worse at peak hours","Voltage drop, possibly loose neutral, undersized wiring, or weak supply","Have an electrician check the neutral and connections. Report persistent supply-side voltage problems to the electricity provider.","Yes","medium","lights dim fridge ac starts voltage"),
    ("el_006","Fan hums but doesn't spin","Fan ghoomti nahi, bas ghun ghun karti hai; haath se ghumao to dheere chalti hai.","The fan does not spin; it only hums. If I spin it by hand, it moves slowly.","Humming; blades move slowly if spun by hand","Possible failed fan capacitor or mechanical jam","Switch it off and do not keep it humming; the motor can overheat. Have an electrician or fan technician inspect it.","Yes","low","fan hums does not spin capacitor"),
    ("el_007","Fan runs at one speed only","Speed regulator ka koi asar nahi, fan full par hi chalti hai.","The speed regulator has no effect; the fan runs at full speed only.","No speed change when regulator is adjusted","Faulty regulator or capacitor","Have an electrician check the regulator and capacitor. Do not open the regulator or wiring while powered.","Yes","low","fan one speed regulator"),
    ("el_008","Fan wobbles badly","Ceiling fan tez speed par shake karti hai badly.","The ceiling fan shakes badly at high speed.","Visible wobble; possibly loose rod clamp or bent blades","Loose mounting or unbalanced or bent blades","Stop using it at high speed, and switch it off if shaking is severe. A technician should check the mounting and blades because the fan may fall.","Yes","medium","ceiling fan wobbles shakes"),
    ("el_009","Tingling shock from appliance body","Fridge ko touch karne par halki current lagti hai.","I feel a mild electric shock when I touch the refrigerator.","Mild shock from refrigerator or washing-machine body; sometimes taps too","Missing or faulty earthing or electrical leakage","Stop touching or using the appliance. Keep others away and call an electrician urgently to check leakage and earthing. Do not try to test it by touch.","Yes","high","tingling shock fridge appliance body earthing"),
    ("el_010","Extension board hot/melting","My extension board gets hot with the heater and kettle plugged in together.","My extension board gets hot when the heater and kettle are plugged into it together.","Warm or melted plastic; smell; heavy loads on one board","Overloaded extension board; fire risk","If safe, switch off and unplug without touching hot, melted, sparking, or damaged parts. Keep it out of use and have the setup checked. Do not reuse the damaged board.","No (replace damaged board)","high","extension board hot melting heater kettle"),
    ("el_011","Breaker trips when it rains","Barish hoti hai to breaker gir jata hai, sometimes for hours.","The breaker trips when it rains, sometimes for hours.","Rain-linked trips; outdoor wiring or roof lights on that circuit","Water entering outdoor joints or wiring","Keep the affected circuit off. Do not inspect wet wiring yourself. An electrician should locate and seal the water entry before the circuit is used again.","Yes","high","breaker trips rain outdoor wiring"),
    ("el_012","Bulbs burn out repeatedly in one room","Meray room ki energy savers har do haftay kharab ho jati hain.","The energy-saving bulbs in my room burn out every couple of weeks.","Frequent burnouts in one room; sometimes bulbs are brighter than normal","Possible loose neutral or over-voltage on that circuit","Have an electrician check circuit connections and voltage. If bulbs are unusually bright, switch the circuit off if safe and seek prompt help.","Yes","medium","bulbs burn out repeatedly one room"),
    ("el_013","Some lights dead on UPS","Load shedding par UPS lounge chala raha hai but bedroom lights nahi chalte, jo pehle chalte thay.","During load-shedding, the UPS powers the lounge, but the bedroom lights that used to work on it no longer turn on.","Some circuits dead on UPS; others work","UPS circuit wiring, sockets, or battery-capacity issue","Have a UPS technician or electrician check the output circuits and battery capacity. Do not keep adding loads.","Yes","low","some lights dead on ups"),
    ("el_014","Generator runs but no power","Generator chal raha hai but ghar mein kuch nahi chalta.","The generator is running, but nothing in the house has power.","Generator engine runs; no household circuits powered","Changeover-switch position, generator breaker, or changeover fault","Only check the clearly labelled changeover position if it is safe and familiar. Do not open the panel. Otherwise call a generator technician or electrician.","Sometimes","medium","generator runs no power changeover"),
    ("el_015","Switch plate feels warm","Kitchen switch plate motor ke baad garam lagti hai.","The kitchen switch plate feels warm after the motor runs.","Warm or hot plate; possible buzzing","Overloaded circuit or failing switch contacts","Stop using the affected switch or load. If it is hot, buzzing, or smells burnt, switch off its MCB if safe and call an electrician promptly.","Yes","high","switch plate warm hot buzzing"),
    ("el_016","Exposed wires from wall","Stairway ki deewar se khuli wires nikal rahi hain.","Bare wires are sticking out of the stairway wall.","Bare conductors within reach","Treat the wires as live, whether abandoned or active","Keep everyone, especially children, away. Do not touch or move the wires. Call an electrician to make the area safe.","Yes","emergency","exposed bare wires wall"),
    ("el_017","One room completely dead","TV lounge sab kuch band hai; baqi ghar theek hai.","Everything in the TV lounge is off, but the rest of the house is fine.","One area dead; neighbours or other rooms have power","Branch MCB tripped or branch-wiring fault","If there are no danger signs, check the clearly labelled MCB once. If it trips again, leave it off and call an electrician. Do not open the panel.","If it trips again","medium","one room completely dead power"),
    ("el_018","Lights flicker in one room only","Ek room ki lights flicker karti hain jab fan on hota hai; baqi theek.","The lights in one room flicker when the fan is switched on; the rest of the house is fine.","Room-limited flicker; worse with load","Loose connection in that room's switch or junction box","Have an electrician inspect and repair the connection. Do not open the switch box yourself.","Yes","medium","lights flicker one room fan"),
    ("el_019","Electric geyser not heating","Electric geyser thanda pani de raha hai.","The electric water heater is giving cold water.","No heating; breaker may appear normal","Heating-element or thermostat fault","A technician should inspect it. Never open an electric geyser yourself; water and electricity create a serious hazard.","Yes","medium","electric geyser not heating"),
    ("el_020","Bang from main board, total outage","Main board se dham ki awaaz aur chamak, phir poora ghar band.","There was a bang and flash from the main electrical board, and then the whole house lost power.","Flash or bang; total loss of power; possibly burnt smell","Major short circuit or failing main breaker","Do not approach or open the panel. Keep people away and call an electrician immediately. If the fault appears to be on the supply side, contact the electricity provider too.","Yes","emergency","bang flash main board total outage"),
    ("el_021","Devices died in a thunderstorm","Kal raat toofan mein TV aur decoder dono kharab ho gaye.","Last night, during the storm, both the TV and decoder stopped working.","Appliances failed after storm; household power otherwise works","Possible voltage-surge damage","Have the devices checked. For the future, use suitable surge protection and unplug sensitive electronics before severe storms when it is safe to do so.","Sometimes","low","devices died thunderstorm surge"),
    ("el_022","Washing machine trips breaker every wash","Har dafa washing machine chalao breaker gir jata hai mid-cycle.","Every time I run the washing machine, the breaker trips in the middle of the cycle.","Repeated trips with one appliance","Appliance fault, such as heater or pump leakage, or an overloaded circuit","Stop using the machine and arrange brand-warranty service or an electrician's inspection. Never install a larger breaker to stop the trips.","Yes","high","washing machine trips breaker every wash"),

    # Plumbing (22)
    ("pl_001","Tap drips constantly","Kitchen ka tap raat bhar tapakta rehta hai even fully closed.","The kitchen tap drips all night even when it is fully closed.","Steady drip while tap is closed","Worn tap washer","Close the angle valve and replace the washer, if you know how to do so safely.","No","low","tap drips constantly washer"),
    ("pl_002","Water sprays at the handle","Tap kholte hi handle ke neeche se pani fount hota hai.","As soon as I open the tap, water sprays from underneath the handle.","Leak at spindle only when tap is open","Worn packing or gland","Turn off the water supply to the tap. The packing nut may need gentle tightening or repacking; replace the tap if the leak continues.","No","low","water sprays handle tap packing"),
    ("pl_003","Mixer tap very stiff","Bath mixer itna tight hai ki mother turn nahi kar sakti.","The bathroom mixer tap is so stiff that my mother cannot turn it.","Hard to rotate; possibly no leak","Dry gland or worn cartridge","Turn off the angle valves before any work. A suitable cartridge or tap repair may be needed; do not force the handle.","No","low","mixer tap stiff hard turn cartridge"),
    ("pl_004","Motor hums but doesn't start","Motor ghun ghun karti hai but pani nahi uthati.","The water pump only hums and does not pump water.","Humming; no rotation; may trip","Jammed impeller, failed capacitor, or electrical fault","Switch it off. Repeated attempts can burn the winding. Call a pump technician or electrician.","Yes","medium","water motor hums does not start"),
    ("pl_005","Motor runs but no water","Motor chal rahi hai but tank tak pani nahi pohnchta; kal tak theek tha.","The motor is running, but water is not reaching the tank; it was working yesterday.","Motor spins; no discharge","Clogged foot valve, air leak in suction pipe, or empty underground tank","Check the tank's water level only if safely accessible. Do not open electrical pump parts. If the tank has water and the pump still delivers none, call a plumber or pump technician.","Sometimes","medium","motor runs no water tank foot valve"),
    ("pl_006","Tank fills very slowly","Overhead tank bharne mein ab ghantay lagte hain.","The overhead tank now takes hours to fill.","Weak discharge; motor not overheating","Worn impeller, partly clogged foot valve, or delivery-pipe leak","Have a pump shop or plumber inspect the impeller, foot valve, and delivery line.","Yes","medium","overhead tank fills slowly weak motor"),
    ("pl_007","Motor overheats and trips","Motor bohot garam ho jati hai aur kuch dair baad trip bhi karti hai.","The motor becomes very hot and trips after running for a while.","Hot motor body; trips after minutes","Low voltage, jammed impeller, or ageing winding","Stop using the pump. Have an electrician or motor rewinder inspect it; do not keep resetting or restarting it.","Yes","high","motor overheats trips"),
    ("pl_008","Overhead tank overflows","Subah subah tank overflow karta hai, pani chhat se beh kar jata hai.","The overhead tank overflows in the morning, and water runs off the roof.","Overflow even when motor is off, or automatic switch fails to stop filling","Faulty float valve or automatic on/off switch","Arrange repair or replacement of the float valve or automatic switch. If water is near electrical equipment, keep away and get urgent help.","No (technician if electrical switch)","medium","overhead tank overflows float valve"),
    ("pl_009","Weak pressure in one bathroom","Naye bathroom ke taps mein bohot kam pressure hai; baqi ghar theek.","The taps in the new bathroom have very low pressure, while the rest of the house is fine.","Low flow at one point or one bathroom only","Clogged tap aerator or partly closed valve","If the tap has a removable nozzle, clean its mesh and check that the visible valve is open. Do not force stuck fittings.","No","low","weak pressure one bathroom tap aerator"),
    ("pl_010","Kitchen sink drains slowly","Kitchen sink mein pani khara rehta hai, minutes lagte hain jane mein.","Water stands in the kitchen sink and takes minutes to drain.","Slow drain in sink only; worse after cooking","Grease and food buildup in the trap","Try hot (not boiling) water with dish soap. Clean an accessible U-bend only if you can safely contain the water with a bucket. Avoid acid drain cleaners and never mix chemicals.","No","low","kitchen sink drains slowly grease"),
    ("pl_011","Bathroom floor drain blocked","Nahate waqt pani pairon par charh jata hai, bohot dair mein jata hai.","During a shower, water rises around my feet and takes a long time to drain.","Standing water on bathroom floor","Hair and soap blockage in floor trap","Remove visible hair from the drain cover if safe and use a suitable plunger. If multiple fixtures are blocked together, stop using water and call a plumber for the main line.","Sometimes","medium","bathroom floor drain blocked slow"),
    ("pl_012","Commode clogged","Commode block hai; flush karo to pani brim tak charh jata hai.","The toilet is blocked; when I flush, the water rises almost to the rim.","Water rises in the bowl after flushing","Blockage in the toilet trap","Do not flush again. Use a toilet plunger if the water level is safe; call a plumber if it does not clear. Avoid chemical drain cleaners.","Sometimes","medium","commode toilet clogged water rises"),
    ("pl_013","Sewer smell in bathroom","Bathroom se nalli ki badboo aati hai, subah zyada.","There is a sewer smell coming from the bathroom, especially in the morning.","Smell from floor drain","Floor-trap water seal may have dried up","Pour water into the floor drain to restore the trap seal. If the smell persists, ask a plumber to inspect the vent and drain line.","No","low","sewer smell bathroom floor drain"),
    ("pl_014","Toilet runs continuously","Commode flush ke ghanton baad bhi bolta rehta hai.","The toilet keeps running for hours after being flushed.","Continuous trickle into the bowl; rising water bill","Worn flush flapper or misadjusted float","If the cistern is designed for safe access, inspect the visible mechanism and ask a plumber to clean, adjust, or replace the flapper or float. Do not force brittle parts.","No","low","toilet runs continuously flapper float"),
    ("pl_015","Leak under kitchen sink","Sink ke cabinet mein pani jama rehta hai, bottles geeli hain.","Water collects in the cabinet under the sink, and the bottles stored there are wet.","Damp cabinet; drips at trap joints when tap runs","Loose trap joint or worn trap washer","Place a bucket underneath and stop using the sink if the leak is significant. Hand-tighten only a visibly loose plastic trap nut gently; call a plumber if it continues.","No","low","leak under kitchen sink cabinet"),
    ("pl_016","Damp patch on ceiling below bathroom","Lounge ki chhat par damp patch barh raha hai, bathroom ke neeche.","A damp patch is growing on the lounge ceiling beneath the bathroom.","Growing damp ring; worse after baths; peeling paint","Hidden leak in drain pipe, joint, or bathroom floor","A plumber must trace the leak. Avoid using the affected bathroom if the leak is worsening; keep away from sagging ceiling areas and any wet electrical fittings.","Yes","high","damp patch ceiling below bathroom leak"),
    ("pl_017","Gas geyser not igniting","Geyser ka burner hi nahi jalta, na flame na spark.","The geyser burner does not ignite; there is no flame or spark.","No flame; pilot may be off; other gas appliances may work","Pilot out, flat igniter battery, or no gas to the unit","Follow the manufacturer's manual only for ordinary user controls. If you smell gas, hear hissing, or feel unwell, do not troubleshoot: leave and follow the gas-leak emergency procedure.","Sometimes","low","gas geyser not igniting no flame"),
    ("pl_018","Geyser flame dies during use","Geyser jalta hai but pani garam nahi hota, aur shower ke beech flame bujh jati hai.","The geyser lights, but the water does not stay hot and the flame goes out during a shower.","Flame cuts out while water flows; possibly yellow flame","Worn diaphragm or water valve, or low gas pressure","Stop using it if the flame is yellow, unstable, or produces soot. Have a qualified gas technician inspect it; ensure the area is ventilated.","Yes","medium","geyser flame dies during use yellow flame"),
    ("pl_019","Electric geyser leaking from bottom","Electric geyser ke neeche se pani tapak raha hai.","Water is dripping from the bottom of the electric geyser.","Drips under tank; rust streaks","Possible tank corrosion or failure","Switch off its breaker only if safely accessible and the area is dry. Do not touch wet electrical parts or continue using it. Call a technician; replacement may be necessary.","Yes","high","electric geyser leaking bottom rust"),
    ("pl_020","Gas smell near geyser","Bathroom mein gas ki strong smell aa rahi hai near the geyser.","There is a strong smell of gas in the bathroom near the geyser.","Gas or rotten-egg odour; possible hissing","Suspected gas leak; treat as an emergency","Do NOT operate switches, use flames, or use a phone inside the affected area. Leave immediately. Ventilate only if it can be done without delay or risk; close the gas valve only if safely reachable on the way out. From outside, call the gas emergency service (SNGPL 1199, if it is your provider) or local emergency services.","No DIY; emergency help","emergency","gas smell geyser hissing"),
    ("pl_021","Banging in pipes when pump stops","Motor band hone par pipes mein dhad dhad ki awaaz aati hai.","The pipes make a loud banging noise when the pump stops.","Knocking immediately after pump stops; pipes may shake","Water hammer, loose pipes, or air in the line","A plumber can secure loose pipe clips and assess whether a suitable check valve or water-hammer arrester is needed. Do not modify pressurised plumbing yourself.","Sometimes","low","banging pipes pump stops water hammer"),
    ("pl_022","Washing machine backs up","Machine drain karte waqt bathroom floor par pani aa jata hai.","Water comes onto the bathroom floor when the washing machine drains.","Water rises from floor drain during pump-out","Partly blocked standpipe or drain line","Stop the wash cycle if water is overflowing. Clear only an accessible drain cover safely; call a plumber if it backs up from the main line or affects multiple fixtures.","Sometimes","medium","washing machine backs up drain"),
]

def _make_scenario(row: tuple[str, ...]) -> dict[str, Any]:
    scenario_id, problem, complaint, complaint_en, symptoms, cause, action, pro, urgency, keywords = row
    category = "ac" if scenario_id.startswith("ac_") else (
        "electrician" if scenario_id.startswith("el_") else "plumber"
    )
    return {
        "id": scenario_id,
        "category": category,
        "category_label": CATEGORIES[category],
        "problem": problem,
        "example_complaint": complaint,
        "example_complaint_en": complaint_en,
        "key_symptoms": [part.strip() for part in symptoms.split(";")],
        "likely_cause": cause,
        "what_to_do": action,
        "professional_help": pro,
        "urgency": urgency,
        "requires_expert_verification": (
            urgency in {"medium", "high", "emergency"} or pro not in {"No", "No (basic checks only)"}
        ),
        "retrieval_keywords": [part.strip() for part in keywords.split()],
        "is_emergency": urgency == "emergency",
    }

SCENARIOS = [_make_scenario(row) for row in _RAW_SCENARIOS]
SCENARIOS_BY_ID = {item["id"]: item for item in SCENARIOS}

EMERGENCY_SCENARIO_IDS = {
    "ac_018", "ac_019",
    "el_003", "el_004", "el_016", "el_020",
    "pl_020",
}

# Deterministic safety gates. These are intentionally conservative. The
# application should call detect_emergency() before asking normal questions.
EMERGENCY_TERMS = (
    "gas smell", "smell of gas", "gas leak", "rotten egg smell",
    "sparks", "spark", "smoke", "burning smell", "burning plastic",
    "exposed wire", "exposed wires", "bare wire", "electric shock",
    "tingling shock", "bang from main board", "flash from main board",
    "water near electrical", "flooding near electrical",
)

SAFETY_MESSAGES = {
    "electrical": (
        "Possible electrical danger. Keep people away. Do not touch the appliance, "
        "socket, exposed wires, or wet area. Switch off the relevant breaker only "
        "if it is safely accessible without approaching the hazard. Contact a "
        "qualified electrician or emergency service."
    ),
    "gas": (
        "Possible gas leak. Do not operate switches, use flames, or use a phone "
        "inside the affected area. Leave immediately. From outside, call your gas "
        "provider's emergency line (SNGPL 1199 if applicable) or local emergency "
        "services. Do not re-enter until it is declared safe."
    ),
    "water_electricity": (
        "Possible water-and-electricity hazard. Keep away from the water and "
        "electrical equipment. Do not touch switches or appliances in the wet "
        "area. Get qualified emergency assistance."
    ),
}

FALLBACK = {
    "ac": {
        "problem": "The AC issue could not be identified confidently.",
        "solution": "Turn the AC off if it is making unusual noises, overheating, leaking heavily, or showing electrical warning signs. Do not open either unit. Escalate to a qualified AC technician.",
    },
    "electrician": {
        "problem": "The electrical issue could not be identified confidently.",
        "solution": "Do not open electrical panels or touch exposed, hot, wet, or damaged equipment. If there are sparks, smoke, burning smells, shocks, or repeated breaker trips, keep the circuit off if safe and contact an electrician urgently.",
    },
    "plumber": {
        "problem": "The plumbing issue could not be identified confidently.",
        "solution": "If safe, stop the water at the nearest accessible valve. Do not touch electrical equipment in a wet area. Escalate to a plumber; if gas is suspected, leave immediately and use the gas emergency procedure.",
    },
}

def normalize_text(text: str) -> str:
    """Lowercase text and collapse punctuation/whitespace for simple retrieval."""
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def get_scenarios(category: str | None = None) -> list[dict[str, Any]]:
    """Return all scenarios, or scenarios for one category."""
    if category is None:
        return list(SCENARIOS)
    return [item for item in SCENARIOS if item["category"] == category]


def get_scenario(scenario_id: str) -> dict[str, Any] | None:
    """Look up a scenario by its stable ID."""
    return SCENARIOS_BY_ID.get(scenario_id)


def detect_category(text: str) -> str | None:
    """
    Lightweight category hint only; not a diagnosis.
    Returns None when there is no clear category signal.
    """
    normalized = normalize_text(text)
    scores = {}
    for category, words in CATEGORY_KEYWORDS.items():
        scores[category] = sum(1 for word in words if normalize_text(word) in normalized)
    if not scores or max(scores.values()) == 0:
        return None
    highest = max(scores.values())
    winners = [key for key, value in scores.items() if value == highest]
    return winners[0] if len(winners) == 1 else None


def detect_emergency(text: str, answers: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """
    Return a safety response before normal diagnosis when danger is reported.
    Answers may contain electrical_safety_sign, plumbing_smell, or similar IDs.
    """
    normalized = normalize_text(text)
    answer_values = " ".join(
        normalize_text(str(value)) for value in (answers or {}).values() if value is not None
    )
    combined = f"{normalized} {answer_values}"

    if any(term in combined for term in ("gas smell", "smell of gas", "gas leak", "rotten egg", "gas smell near geyser")):
        return {"is_emergency": True, "type": "gas", "message": SAFETY_MESSAGES["gas"], "skip_questions": True}

    if any(term in combined for term in ("water near electrical", "flooding near electrical", "wet electrical")):
        return {"is_emergency": True, "type": "water_electricity", "message": SAFETY_MESSAGES["water_electricity"], "skip_questions": True}

    if any(term in combined for term in (
        "sparks", "spark", "smoke", "burning smell", "burning plastic",
        "exposed wire", "exposed wires", "bare wire", "electric shock",
        "tingling shock", "bang from main board", "flash from main board",
    )):
        return {"is_emergency": True, "type": "electrical", "message": SAFETY_MESSAGES["electrical"], "skip_questions": True}

    return None


def find_text_candidates(text: str, category: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """
    Retrieve possible scenario candidates from complaint text.
    This is keyword retrieval, NOT final diagnosis. The caller must ask
    clarifying questions and use deterministic checks before showing a result.
    """
    normalized = normalize_text(text)
    tokens = set(normalized.split())
    candidates = []
    for scenario in get_scenarios(category):
        keywords = scenario["retrieval_keywords"]
        score = sum(1 for keyword in keywords if keyword in tokens)
        # Also compare useful multi-word phrases from problem and symptoms.
        phrase_text = normalize_text(
            scenario["problem"] + " " + " ".join(scenario["key_symptoms"])
        )
        score += sum(2 for token in set(phrase_text.split()) if token in tokens and len(token) > 3)
        if score:
            candidates.append((score, scenario))
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return [dict(item, retrieval_score=score) for score, item in candidates[:limit]]


def validate_scenario_catalogue() -> list[str]:
    """Return catalogue integrity errors; an empty list means basic checks pass."""
    errors = []
    expected = {"ac": 22, "electrician": 22, "plumber": 22}
    if len(SCENARIOS) != 66:
        errors.append(f"Expected 66 scenarios, found {len(SCENARIOS)}.")
    for category, count in expected.items():
        actual = len(get_scenarios(category))
        if actual != count:
            errors.append(f"Expected {count} {category} scenarios, found {actual}.")
    ids = [item["id"] for item in SCENARIOS]
    if len(ids) != len(set(ids)):
        errors.append("Scenario IDs are not unique.")
    missing_emergencies = EMERGENCY_SCENARIO_IDS - set(SCENARIOS_BY_ID)
    if missing_emergencies:
        errors.append(f"Missing emergency scenario IDs: {sorted(missing_emergencies)}")
    for item in SCENARIOS:
        for field in ("problem", "example_complaint", "example_complaint_en",
                      "key_symptoms", "likely_cause", "what_to_do", "urgency"):
            if not item.get(field):
                errors.append(f"{item['id']} is missing {field}.")
    return errors


# Compatibility exports for older app.py code.
# New implementation should use SCENARIOS / find_text_candidates /
# detect_emergency and its own explicit answer-to-scenario matching logic.
KEYWORDS = CATEGORY_KEYWORDS
RULES = []
