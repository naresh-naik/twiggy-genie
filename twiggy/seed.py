"""Validate the original challenge archive before using its JSON."""

import hashlib
import json
import os
import zipfile
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

from .db import Dish, Restaurant, Session

archive = Path("1797832421911-twiggy_genie_v1.zip")
digest = "c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f"


def load():
    if not archive.exists():
        with urlopen(
            "https://d2ufls9ug2ki79.cloudfront.net/uploaded/" + archive.name, timeout=30
        ) as r:
            raw = r.read()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Unexpected dataset")
        archive.write_bytes(raw)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise ValueError("Unexpected dataset")
    with zipfile.ZipFile(archive) as z:
        restaurants, dishes, intents = [
            json.loads(z.read(f"twiggy_genie_v1/{key}.json"))
            for key in ("restaurants", "dishes", "intents")
        ]
    assert len(restaurants) == 120 and len(dishes) == 3000 and len(intents) == 40
    assert (
        len({r["city"] for r in restaurants}) == 6
        and sum(not r["is_open"] for r in restaurants) == 9
    )
    assert Counter(d["restaurant_id"] for d in dishes) == {r["id"]: 25 for r in restaurants}
    return restaurants, dishes, intents


def seed():
    # A restart must not depend on the download. Set RESEED=1 to refresh an existing catalogue.
    with Session() as db:
        complete = (db.query(Restaurant).count(), db.query(Dish).count()) == (120, 3000)
    if complete and not os.getenv("RESEED"):
        return print("Catalogue already present")
    restaurants, dishes, _ = load()
    with Session.begin() as db:
        for model, rows in [(Restaurant, restaurants), (Dish, dishes)]:
            existing = {obj.id: obj for obj in db.query(model)}
            for item in rows:
                if item["id"] in existing:
                    existing[item["id"]].data = item
                else:
                    fields = {"restaurant_id": item["restaurant_id"]} if model == Dish else {}
                    db.add(model(id=item["id"], data=item, **fields))
            db.flush()
    print("Verified 120 restaurants, 3000 dishes and 40 intents")


if __name__ == "__main__":
    seed()
