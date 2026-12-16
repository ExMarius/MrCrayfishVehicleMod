#!/usr/bin/env python3
"""Diagnostic pentru pachetul de moduri 1.16.5.

Scanează jar-urile descărcate în folder și raportează:
  * ce moduri înregistrează / interoghează capabilități pe ItemStack
    (AttachCapabilitiesEvent<ItemStack>, initCapabilities cu ICapabilityProvider) -
    candidații principali pentru bug-ul de stacking din Sophisticated Backpacks;
  * ce moduri au configurații Mixin și ce clase modifică (inclusiv compat cu
    sophisticatedbackpacks / biggerstacks);
  * ce moduri referențiază clase din sophisticatedbackpacks (straturi compat).

Rulare: python3 diagnostic.py <folder_mods> > DIAGNOSTIC.txt
"""
import re
import sys
import zipfile
from pathlib import Path

# Șiruri din constant pool-ul fisierelor .class (căutare pe bytes, suficient pentru identificatori)
PAT = {
    "attach": b"AttachCapabilitiesEvent",
    "itemstack": b"net/minecraft/item/ItemStack",
    "provider": b"ICapabilityProvider",
    "serializable": b"ICapabilitySerializable",
    "initcaps": b"initCapabilities",
    "sb": b"sophisticatedbackpacks",
    "bs": b"biggerstacks",
    "fluid_item": b"FLUID_HANDLER_ITEM_CAPABILITY",
    "energy": b"CapabilityEnergy",
    "itemhandler": b"CAPABILITY",
    "caps_serializable": b"ICapabilitySerializable",
    "forgecaps": b"ForgeCaps",
    "item_toss": b"ItemTossEvent",
    "item_pickup_ev": b"EntityItemPickupEvent",
    "item_entity": b"net/minecraft/entity/item/ItemEntity",
    "settag": b"setTag",
    "getorcreatetag": b"getOrCreateTag",
    "getshare": b"getShareTag",
}
# semnătura generică: AttachCapabilitiesEvent<Lnet/minecraft/item/ItemStack;>;
GENERIC = re.compile(rb"AttachCapabilitiesEvent<L?([A-Za-z0-9_/$]+);?>?")
CAP_GENERIC = re.compile(rb"getCapability<L?([A-Za-z0-9_/$]+);?>")


def scan_jar(path: Path):
    res = {
        "attach_classes": [],
        "attach_generics": set(),
        "itemcap_classes": [],
        "initcaps_classes": [],
        "sb_classes": [],
        "bs_classes": [],
        "mixins": [],
        "classes_total": 0,
        "caps_serializable": [],
        "forgecaps": [],
        "pickup_handlers": [],
        "item_mutators": [],
        "share_tag": [],
    }
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        res["bad"] = True
        return res
    names = zf.namelist()
    # config-uri mixin (json la rădăcină sau în META-INF)
    for n in names:
        if n.endswith(".json") and "mixin" in n.lower() and (n.count("/") == 0 or n.startswith("META-INF/")):
            try:
                import json as _json
                data = _json.loads(zf.read(n).decode("utf-8", "replace"))
                mix = data.get("mixins") or []
                client = data.get("client") or []
                server = data.get("server") or []
                res["mixins"].append((n, [str(x) for x in mix], [str(x) for x in client], [str(x) for x in server]))
            except Exception as e:  # noqa: BLE001
                res["mixins"].append((n, ["<eroare: %s>" % e], [], []))
    for info in zf.infolist():
        n = info.filename
        if not n.endswith(".class"):
            continue
        if n.endswith("module-info.class") or n.endswith("package-info.class"):
            continue
        res["classes_total"] += 1
        try:
            b = zf.read(info)
        except Exception:  # noqa: BLE001
            continue
        short = n[:-6].replace("/", ".")
        if PAT["attach"] in b:
            cls = short.split(".")[-1]
            res["attach_classes"].append(short)
            for m in GENERIC.finditer(b):
                g = m.group(1).decode("ascii", "replace").lstrip("L").rstrip(";")
                res["attach_generics"].add(g)
            if cls in ("package-info",) or "$" in cls:
                pass
        if PAT["attach"] in b and PAT["itemstack"] in b:
            res["itemcap_classes"].append(short)
        if PAT["initcaps"] in b and (PAT["provider"] in b or PAT["serializable"] in b):
            res["initcaps_classes"].append(short)
        if PAT["sb"] in b:
            res["sb_classes"].append(short)
        if PAT["bs"] in b:
            res["bs_classes"].append(short)
        if PAT["caps_serializable"] in b:
            res["caps_serializable"].append(short)
        if PAT["forgecaps"] in b:
            res["forgecaps"].append(short)
        has_item_entity = PAT["item_entity"] in b
        if PAT["item_toss"] in b or PAT["item_pickup_ev"] in b or (has_item_entity and PAT["item_pickup_ev"] in b):
            res["pickup_handlers"].append(short)
        if has_item_entity and b"ItemStack" in b and (PAT["settag"] in b or PAT["getorcreatetag"] in b):
            res["item_mutators"].append(short)
        if PAT["getshare"] in b:
            res["share_tag"].append(short)
    zf.close()
    return res


def main() -> int:
    if len(sys.argv) != 2:
        print("folosire: diagnostic.py <folder_mods>", file=sys.stderr)
        return 2
    mods_dir = Path(sys.argv[1])
    jars = sorted(mods_dir.glob("*.jar"))
    if not jars:
        print("nu am gasit jar-uri in", mods_dir)
        return 1

    print("# Diagnostic pachet moduri 1.16.5")
    print("# Pentru fiecare jar: capabilitati pe ItemStack, mixin-uri, referinte la Sophisticated Backpacks")
    print()
    suspecti_itemcap = []
    scan_cache = {}
    for jar in jars:
        r = scan_jar(jar)
        scan_cache[jar.name] = r
        print("=" * 78)
        print(jar.name)
        print("  clase scanate: %d" % r["classes_total"])
        if r.get("bad"):
            print("  !! jar invalid")
            continue
        if r["attach_classes"]:
            print("  AttachCapabilitiesEvent in clase:")
            for c in sorted(r["attach_classes"]):
                print("    -", c)
            if r["attach_generics"]:
                print("    tipuri (din semnatura generica):", ", ".join(sorted(r["attach_generics"])))
        else:
            print("  AttachCapabilitiesEvent: nicio referinta")
        if r["itemcap_classes"]:
            suspecti_itemcap.append((jar.name, r["itemcap_classes"]))
            print("  >>> clase cu AttachCapabilitiesEvent + ItemStack (posibil capabilitati pe stack-uri de item):")
            for c in sorted(r["itemcap_classes"]):
                print("      *", c)
        if r["initcaps_classes"]:
            print("  clase cu initCapabilities + provider/serializable (capabilitati pe item):")
            for c in sorted(r["initcaps_classes"]):
                print("      *", c)
        if r["sb_classes"]:
            print("  referinte la sophisticatedbackpacks:")
            for c in sorted(r["sb_classes"])[:40]:
                print("      >", c)
        if r["bs_classes"] and not jar.name.startswith("biggerstacks"):
            print("  referinte la biggerstacks:")
            for c in sorted(r["bs_classes"])[:20]:
                print("      >", c)
        if r["caps_serializable"]:
            print("  clase care implementeaza ICapabilitySerializable (capabilitati care SE SALVEAZA in NBT/ForgeCaps):")
            for c in sorted(r["caps_serializable"]):
                print("      *", c)
        if r["forgecaps"]:
            print("  referinte la ForgeCaps:")
            for c in sorted(r["forgecaps"]):
                print("      >", c)
        if r["pickup_handlers"]:
            print("  clase care asculta evenimente de item aruncat/ridicat:")
            for c in sorted(r["pickup_handlers"]):
                print("      -", c)
        if r["item_mutators"]:
            print("  clase care ating ItemEntity + modifica tag-ul ItemStack (posibil sa puna NBT pe iteme cazute):")
            for c in sorted(r["item_mutators"]):
                print("      -", c)
        if r["share_tag"]:
            print("  clase cu getShareTag (modifica ce NBT se trimite clientului):")
            for c in sorted(r["share_tag"]):
                print("      -", c)
        if r["mixins"]:
            for cfg, mix, cli, srv in r["mixins"]:
                tot = mix + cli + srv
                print("  config mixin %s (%d intrari):" % (cfg, len(tot)))
                for m in tot:
                    if any(k in m.lower() for k in ("sophisticated", "backpack", "biggerstack", "carry")):
                        print("      !", m)
                if len(tot) <= 40:
                    for m in tot:
                        print("      -", m)
                else:
                    print("      (prea multe, afisez doar compat: mai sus)")
        print()

    print("=" * 78)
    print("# REZUMAT 1: moduri cu clasa ce refera AttachCapabilitiesEvent + ItemStack")
    if suspecti_itemcap:
        for name, cls in suspecti_itemcap:
            print("  *", name, "->", ", ".join(sorted(cls)))
    else:
        print("  (niciunul)")

    print()
    print("# REZUMAT 2: moduri cu capabilitati SERIALIZABILE pe itemi (ICapabilitySerializable / ForgeCaps)")
    found = False
    for jar in jars:
        r = scan_cache[jar.name]
        if r["caps_serializable"] or r["forgecaps"]:
            found = True
            print("  *", jar.name)
            for c in sorted(r["caps_serializable"]):
                print("      ICapabilitySerializable:", c)
            for c in sorted(r["forgecaps"]):
                print("      ForgeCaps:", c)
    if not found:
        print("  (niciunul)")

    print()
    print("# REZUMAT 3: moduri care ating iteme cazute (ItemEntity) sau evenimente de pickup")
    found = False
    for jar in jars:
        r = scan_cache[jar.name]
        if r["item_mutators"] or r["pickup_handlers"]:
            found = True
            print("  *", jar.name)
            for c in sorted(r["item_mutators"]):
                print("      ItemEntity+tag:", c)
            for c in sorted(r["pickup_handlers"]):
                print("      pickup event:", c)
    if not found:
        print("  (niciunul)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
