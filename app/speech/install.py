"""Download the pinned Bengali model, verifying each file before use."""

import hashlib

import httpx

from app.speech.audio import MODEL

URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/"
    "787e2bde51f316fdd6727dbe37b765f37c766413/bn/bn_BD/google/medium/"
)
FILES = {
    "MODEL_CARD": "9f50140a18a684ea06ffe273388b211736d0aa7569d341bf8245acb8b5846ec4",
    MODEL.name + ".json": "d33f871f293f8351498884ee61b23eba39daf92e760e997d7532d819258788fb",
    MODEL.name: "825dd8c2315957e0287a14b9744eca1852a688bc369ae33cf8d005b28d9e4ab1",
}


def install():
    MODEL.parent.mkdir(exist_ok=True)
    for name, digest in FILES.items():
        path = MODEL.parent / name
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            continue
        response = httpx.get(URL + name, follow_redirects=True, timeout=90)
        response.raise_for_status()
        if hashlib.sha256(response.content).hexdigest() != digest:
            raise ValueError(f"Unexpected content for {name}")
        path.write_bytes(response.content)
    print("Bengali voice verified")


if __name__ == "__main__":
    install()
