"""Label schema shared by the hand-labelling UI and the Claude labeller.

Three groups, as in the original idea:
  Gate   - can this evening be judged at all?
  Scene  - what the sky looked like
  Scales - how good it was (0-4 each), and the verdict: good / okay / bad / cant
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
TIERS = ["good", "okay", "bad", "cant"]      # the verdict, same scale as the hand ratings
TIER_SCORE = {"good": 0.8, "okay": 0.5, "bad": 0.1}  # matches label/human.py; good = score >= 0.6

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
        "tier": {"type": "string", "enum": TIERS},
        "rationale": {"type": "string"},
    },
    "required": ["usable", "unusable_reason", "best_frame", "cloud_cover", "cloud_forms", "horizon_gap",
                 "lighting", "palette", "dominant_hue", "extent", "intensity", "clarity", "tier", "rationale"],
    "additionalProperties": False,
}

RUBRIC = """You rate sunsets for a sunset forecast. You see one evening from one webcam: a strip of frames from about
10 minutes before to about 20 minutes after sunset, in time order, each labelled with minutes from sunset.
Judge the evening by its BEST moment: if any frame shows a sky worth seeing, the evening counts, even if
the colour came and went quickly.

First look carefully, then decide. Fill the scene fields from what you see in the sky toward the sunset
(cloud_cover, cloud_forms, horizon_gap, lighting, palette, dominant_hue, the 0-4 scales at the best frame,
best_frame = 0-based index), then give the verdict in `tier`.

tier - the person this is for rates like this:
- good: "I'd stop and take a photo." The sky has clear warm colour (orange, pink, red, gold, or soft
  pink/lavender) that is strong or covers a good part of the sky; OR the sun itself is the show - a golden
  sun lighting up the water or breaking through clouds with rays. Pretty or dramatic counts; it does not
  have to be fiery. A bright glow behind a skyline with real colour in it counts.
- okay: "Nice, nothing special." Some colour but limited - a thin pink/orange line along the horizon, a
  faint pastel tint, or a bright blue-hour sky without real warm colour.
- bad: "Wouldn't look twice." Grey, overcast or flat; a dark blue dusk with no warm colour; or only a
  small dim strip of colour under heavy dark cloud with most of the scene dark.
- cant: you cannot judge the sky toward the sunset at all - too dark in every frame, fog/rain/dirt covering
  the lens, the camera facing away, or only artificial lights (ski-slope lights, snow guns, street lamps)
  making the picture look colourful. Set usable=false and pick unusable_reason.

Be strict about good: about one evening in five is good. Partly blocked views are fine - rate the sky you
can see. Ignore the foreground, lights on the ground and text overlays. Keep rationale to one short
sentence naming what decided it."""


def clamp_label(d: dict) -> dict:
    for k in SCALES:
        d[k] = max(0, min(4, int(d.get(k, 0))))
    if d.get("tier") not in TIERS:
        d["tier"] = "bad"
    if d["tier"] == "cant":
        d["usable"] = False
    return d


def label_score(d: dict) -> float | None:
    """The 0-1 score stored in the labels table (None when the evening can't be judged)."""
    return TIER_SCORE.get(d["tier"]) if d.get("usable", True) else None
