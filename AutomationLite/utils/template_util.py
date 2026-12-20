import re
from utils.rand_gen import RandGen


def substitute_placeholders(config, mapping=None):
    """Replace {{key}} placeholders recursively: from mapping, else a RandGen attribute of that name, else left as is."""
    if mapping is None:
        mapping = {}
    if isinstance(config, dict):
        return {k: substitute_placeholders(v, mapping) for k, v in config.items()}
    elif isinstance(config, list):
        return [substitute_placeholders(item, mapping) for item in config]
    elif isinstance(config, str):
        placeholders = re.findall(r"{{\s*(\w+)\s*}}", config)
        for key in placeholders:
            if key in mapping:
                replacement = str(mapping[key])
            elif hasattr(RandGen, key):
                replacement = str(getattr(RandGen, key)())
            else:
                replacement = f"{{{{{key}}}}}"
            config = re.sub(r"{{\s*" + re.escape(key) + r"\s*}}", replacement, config)
        return config
    else:
        return config
