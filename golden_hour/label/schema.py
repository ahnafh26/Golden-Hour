"""Label schema shared by the hand-labelling UI and the Claude labeller.

Three groups, as in the original idea:
  Gate   - can this evening be judged at all?
  Scene  - what the sky looked like
  Scales - how good it was (0-4 each, plus an overall 0-10 grade)
"""

UNUSABLE_REASONS = ["none", "too_dark", "fog_or_lens", "greyscale", "obstructed", "wrong_direction",
                    "no_sunset_frames", "other"]
CLOUD_COVER = ["clear", "partly", "mostly", "overcast"]
CLOUD_FORMS = ["cirrus", "cirrostratus", "altocumulus", "altostratus", "cumulus", "stratocumulus",
               "stratus", "fog", "none"]
HORIZON_GAP = ["clear_gap", "partial", "blocked", "no_clouds"]
LIGHTING = ["direct_sun", "underlit_clouds", "afterglow", "none"]
PALETTE = ["grey", "muted", "pastel", "vivid", "fiery"]
DOMINANT_HUE = ["none", "gold", "orange", "red", "pink", "purple", "mixed"]
SCALES = ["extent", "intensity", "clarity"]  # 0-4

JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "usable": {"type": "boolean"},
        "unusable_reason": {"type": "string", "enum": UNUSABLE_REASONS},
        "best_frame": {"type": "integer"},
        "cloud_cover": {"type": "string", "enum": CLOUD_COVER},
        "cloud_forms": {"type": "array", "items": {"type": "string", "enum": CLOUD_FORMS}},
        "horizon_gap": {"type": "string", "enum": HORIZON_GAP},
        "lighting": {"type": "string", "enum": LIGHTING},
        "palette": {"type": "string", "enum": PALETTE},
        "dominant_hue": {"type": "string", "enum": DOMINANT_HUE},
        "extent": {"type": "integer"},
        "intensity": {"type": "integer"},
        "clarity": {"type": "integer"},
        "grade": {"type": "integer"},
        "rationale": {"type": "string"},
    },
    "required": ["usable", "unusable_reason", "best_frame", "cloud_cover", "cloud_forms", "horizon_gap",
                 "lighting", "palette", "dominant_hue", "extent", "intensity", "clarity", "grade", "rationale"],
    "additionalProperties": False,
}

RUBRIC = """\
You are rating how beautiful a sunset was, from webcam frames taken around sunset at one camera on one evening.
Frames are in time order; each is labelled with minutes relative to computed sunset (negative = before).

Gate
- usable=false if you cannot judge the western sky: too dark, fog/rain/snow on the lens, greyscale night-mode
  image, the sky toward the sun is obstructed, the camera clearly faces away from the sunset, or no frame is
  near sunset. Then set unusable_reason, grade=0 and scales=0, and fill scene fields with your best guess.

Scene (judge the sky toward the sunset)
- cloud_cover, cloud_forms (all that apply; "none" if clear), horizon_gap (is there a clear band near the horizon
  letting sunlight under the clouds?), lighting (direct_sun = sun disk visible; underlit_clouds = clouds lit
  from below in colour; afterglow = colour after the sun has set; none = no coloured light), palette, dominant_hue.

Scales, judged at the best moment (best_frame = 0-based index of that frame)
- extent 0-4: how much of the sky is coloured (0 none, 2 a band near the horizon, 4 most of the visible sky)
- intensity 0-4: how saturated/vivid the colour is (0 grey, 2 soft pastel, 4 fiery)
- clarity 0-4: how clean the view is (haze, smog, glare, lens dirt lower it)
- grade 0-10: overall, how worth going outside for. 0-2 dull/grey, 3-4 some colour, 5-6 nice, 7-8 great, 9-10
  spectacular. A clear sky with only a yellow glow is usually 2-4. Underlit clouds in pink/red/orange are 6+.

Keep rationale to one short sentence. Judge the sky only; ignore the foreground, lights, and image overlays."""


def clamp_label(d: dict) -> dict:
    for k in SCALES:
        d[k] = max(0, min(4, int(d.get(k, 0))))
    d["grade"] = max(0, min(10, int(d.get("grade", 0))))
    return d
