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
    for jar in jars:
        r = scan_jar(jar)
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
    print("# REZUMAT: moduri cu clasa ce refera AttachCapabilitiesEvent + ItemStack")
    if suspecti_itemcap:
        for name, cls in suspecti_itemcap:
            print("  *", name, "->", ", ".join(sorted(cls)))
    else:
        print("  (niciunul)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
