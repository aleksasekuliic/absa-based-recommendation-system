"""Aspect taxonomy for extraction. Rendered verbatim into the cached prompt prefix,
so treat every edit as invalidating the cache for the whole batch."""

ASPECTS = {
    # universal -- apply to any product in the corpus
    "price_value":        "whether the price felt justified for what was delivered",
    "build_quality":      "materials, solidity, finish, feels cheap or premium",
    "reliability":        "failures, defects, dead on arrival, how long it lasted",
    "ease_of_setup":      "installation, first run, configuration effort",
    "compatibility":      "works or fails with the buyer's other hardware, OS, or software",
    "size_form_factor":   "physical dimensions, weight, portability, fit in a space",
    "appearance":         "looks, colour, styling, aesthetics",
    "packaging":          "box, protection during shipping, what was included",
    "customer_support":   "seller or manufacturer responsiveness, warranty, returns",

    # performance
    "performance":        "general speed and responsiveness in normal use",
    "read_write_speed":   "measured transfer rates, read/write throughput, benchmark numbers",
    "capacity":           "storage size, usable space, how much it holds",
    "heat":               "how hot the device runs in operation",

    # power
    "battery_life":       "runtime on a charge, standby drain, recharge time",
    "power_consumption":  "electrical draw, efficiency, power supply behaviour",

    # audio
    "sound_quality":      "fidelity, clarity, bass, soundstage, distortion",
    "noise_cancellation": "active noise cancelling or passive isolation from outside sound",
    "operating_noise":    "noise the device itself emits -- fans, coil whine, drive clicking",
    "microphone":         "microphone pickup quality, how the buyer sounded to others",

    # connectivity
    "wireless_connection":"Bluetooth or Wi-Fi pairing, dropouts, connection stability",
    "wifi_range":         "coverage area, distance, dead zones, signal through walls",
    "throughput":         "network transfer speed, bandwidth actually achieved",
    "port_selection":     "number, type, and placement of ports and slots",

    # interaction
    "comfort":            "fit, ergonomics, wearability over time, hand feel",
    "responsiveness":     "input latency, lag, tracking accuracy",
    "controls":           "buttons, switches, dials, remote, on-device UI",

    # visual
    "picture_quality":    "image sharpness, contrast, resolution, viewing angles",
    "brightness_color":   "brightness levels and colour accuracy or calibration",

    # software
    "software_app":       "companion app, web admin interface, firmware updates",
    "driver_support":     "OS drivers, plug-and-play behaviour, driver installation",
}

PROMPT_BLOCK = "\n".join(f"{name}: {gloss}" for name, gloss in ASPECTS.items())
