"""Writes a tar for a test Home Assistant's configuration folder to stdout: the integration, the made-up Switcher that hides the
built-in one, and a made-up Marketplace with one update. Afterwards, copy translations, icons.json and services.yaml from the built-in switcher_kis folder next to it.

Never unpack it on a Home Assistant that controls a home: the made-up Switcher would replace the real one.
"""

import io
import os
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
PLATFORMS = ("button", "climate", "cover", "light", "sensor", "switch")


def skip_caches(info):
    return None if "__pycache__" in info.name else info


def pack(out):
    with tarfile.open(fileobj=out, mode="w|") as tar:
        tar.add(os.path.join(HERE, "..", "custom_components", "switcher_home_trial"), "custom_components/switcher_home_trial", filter=skip_caches)
        fake = "custom_components/switcher_kis"
        tar.add(os.path.join(HERE, "switcher_kis"), fake, filter=skip_caches)
        tar.add(os.path.join(HERE, "..", "tests", "homes.py"), f"{fake}/homes.py")
        tar.add(os.path.join(HERE, "marketplace"), "custom_components/marketplace", filter=skip_caches)
        for platform in PLATFORMS:   # the entities are the built-in ones
            code = f"from homeassistant.components.switcher_kis.{platform} import PARALLEL_UPDATES, async_setup_entry  # noqa: F401\n".encode()
            info = tarfile.TarInfo(f"{fake}/{platform}.py")
            info.size = len(code)
            tar.addfile(info, io.BytesIO(code))


if __name__ == "__main__":
    pack(sys.stdout.buffer)
