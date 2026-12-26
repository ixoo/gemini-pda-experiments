#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Redacted structure map of a MediaTek nvdata tree and its BinRegion copy.

Inputs, all private and read only:
  --tree     a directory holding the extracted nvdata file system
             (for example `debugfs -R 'rdump / OUT' nvdata.img`)
  --lib      the unit's 64-bit libcustom_nvram.so (holds the AP LID table)
  --binregion  optional raw image of the `nvram` partition
  --proinfo    optional raw image of the `proinfo` partition

The output is JSON with names, sizes, offsets, envelope checks and
"equal to compiled default / which offsets differ". It never prints a
record byte, an address, an IMEI, a barcode, a checksum or a hash, so the
output can be published. The layouts it checks are the ones recorded in
this experiment's README; it is an independent model, not vendor code.
"""

import argparse
import json
import os
import re
import struct
import sys

try:
    from elftools.elf.elffile import ELFFile
except ImportError:  # pragma: no cover
    sys.exit("pyelftools is required: pip install pyelftools")

ENTRY = 112          # sizeof one AP table entry in the 64-bit library
NAME_LEN = 70        # file path, NUL padded
PATH_PREFIX = "/data/nvram/"
MAP_ENTRY = 140      # AllMap entry: u32 flags, u32 offset, u32 size, char[128]
BLOCK = 0x20000      # BinRegion tail blocks are counted in 128 KiB from the end


def ranges(idx):
    out = []
    for i in idx:
        if out and out[-1][1] == i - 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return [f"{a:#x}" if a == b else f"{a:#x}-{b:#x}" for a, b in out]


def check_byte(payload):
    """Add even-indexed bytes, XOR odd-indexed ones, keep eight bits."""
    c = 0
    for i, v in enumerate(payload):
        c = (c + v) & 0xff if i % 2 == 0 else c ^ v
    return c


class Lib:
    def __init__(self, path):
        self.f = open(path, "rb")
        self.e = ELFFile(self.f)
        self.data = open(path, "rb").read()
        dynsym = self.e.get_section_by_name(".dynsym")
        self.syms = {s.name: s for s in dynsym.iter_symbols() if s.name}
        self.rel = {}
        for r in self.e.get_section_by_name(".rela.dyn").iter_relocations():
            s = dynsym.get_symbol(r["r_info_sym"])
            if s.name:
                self.rel[r["r_offset"]] = s.name

    def blob(self, name):
        s = self.syms[name]
        a, n = s["st_value"], s["st_size"]
        for seg in self.e.iter_segments():
            if seg["p_type"] == "PT_LOAD" and seg["p_vaddr"] <= a < seg["p_vaddr"] + seg["p_filesz"]:
                o = a - seg["p_vaddr"] + seg["p_offset"]
                return self.data[o:o + n]
        return bytes(n)  # .bss: zero filled

    def int(self, name):
        return struct.unpack("<i", self.blob(name)[:4])[0]

    def table(self, name):
        base = self.syms[name]["st_value"]
        raw = self.blob(name)
        rows = []
        for i in range(len(raw) // ENTRY):
            e = raw[i * ENTRY:(i + 1) * ENTRY]
            path = e[:NAME_LEN].split(b"\0")[0].decode()
            ver = e[NAME_LEN:NAME_LEN + 4].split(b"\0")[0].decode()
            size, count, kind = struct.unpack("<iii", e[76:88])
            rows.append({"path": path, "ver": ver, "record_size": size,
                         "record_count": count, "default_kind": kind,
                         "default": self.rel.get(base + i * ENTRY + 88)})
        return rows

    def named_list(self, name, count, stride=132):
        raw = self.blob(name)
        return [{"name": raw[i * stride:i * stride + 128].split(b"\0")[0].decode(),
                 "lid": struct.unpack("<i", raw[i * stride + 128:i * stride + 132])[0]}
                for i in range(count)]


def ap_files(lib, tree):
    rows = lib.table("g_akCFG_File") + lib.table("g_akCFG_File_Custom")
    out = []
    for lid, r in enumerate(rows):
        rel = r["path"][len(PATH_PREFIX):]
        item = {"lid": lid, "file": rel, "ver": r["ver"],
                "record_size": r["record_size"], "record_count": r["record_count"],
                "default": r["default"]}
        p = os.path.join(tree, rel)
        if not os.path.isfile(p):
            item["present"] = False
            out.append(item)
            continue
        b = open(p, "rb").read()
        item["present"] = True
        item["size"] = len(b)
        payload_len = r["record_size"] * r["record_count"]
        if rel.endswith("FILE_VER"):
            item["format"] = "version list, 74-byte entries"
            item["entries"] = len(b) // 74
            out.append(item)
            continue
        item["envelope"] = (len(b) == payload_len + 2 and b[-2] == 0xaa
                            and check_byte(b[:-2]) == b[-1])
        pay = b[:payload_len]
        if r["default"]:
            d = lib.blob(r["default"])[:payload_len]
            diff = [i for i in range(min(len(pay), len(d))) if pay[i] != d[i]]
            item["vs_default"] = "identical" if not diff else {"bytes": len(diff), "at": ranges(diff)}
        else:
            nz = [i for i, v in enumerate(pay) if v]
            item["no_default"] = "all zero" if not nz else {"nonzero_bytes": len(nz), "at": ranges(nz)}
        out.append(item)
    return out


def file_ver(tree, lib):
    p = os.path.join(tree, "APCFG/APRDCL/FILE_VER")
    if not os.path.isfile(p):
        return None
    b = open(p, "rb").read()
    rows = lib.table("g_akCFG_File") + lib.table("g_akCFG_File_Custom")
    entries = [(b[i:i + 70].split(b"\0")[0].decode(), b[i + 70:i + 74].split(b"\0")[0].decode())
               for i in range(0, len(b) - 73, 74)]
    match = all(n == r["path"].rsplit("/", 1)[1] and v == r["ver"]
                for (n, v), r in zip(entries[1:], rows))
    return {"header": entries[0][0], "entries": len(entries) - 1, "matches_library_table": match}


def allmap(tree):
    m = open(os.path.join(tree, "AllMap"), "rb").read()
    f = open(os.path.join(tree, "AllFile"), "rb").read()
    first = m.find(PATH_PREFIX.encode()) - 12
    ents = []
    for q in range(first, len(m) - MAP_ENTRY + 1, MAP_ENTRY):
        flags, off, size = struct.unpack("<3I", m[q:q + 12])
        name = m[q + 12:q + MAP_ENTRY].split(b"\0")[0].decode(errors="replace")
        ents.append((flags, off, size, name))
    same = differ = missing = 0
    dirs = {}
    for flags, off, size, name in ents:
        rel = name[len(PATH_PREFIX):]
        dirs[rel.rsplit("/", 1)[0]] = dirs.get(rel.rsplit("/", 1)[0], 0) + 1
        p = os.path.join(tree, rel)
        if not os.path.isfile(p):
            missing += 1
        elif open(p, "rb").read() == f[off:off + size]:
            same += 1
        else:
            differ += 1
    return {"map_bytes": len(m), "file_bytes": len(f), "header_bytes": first,
            "entries": len(ents), "sizes_sum_to_AllFile": sum(e[2] for e in ents) == len(f),
            "per_directory": dirs,
            "live_vs_backup": {"identical": same, "differ": differ, "missing": missing}}


def binregion(path, tree):
    p = open(path, "rb").read()
    m = open(os.path.join(tree, "AllMap"), "rb").read()
    f = open(os.path.join(tree, "AllFile"), "rb").read()
    msize, fsize, pad = struct.unpack("<III", p[:12])
    file_at = p.find(f[:64])
    out = {"partition_bytes": len(p), "header": {"map_size_matches": msize == len(m),
           "file_size_matches": fsize == len(f), "third_word_all_ones": pad == 0xffffffff},
           "AllMap_at_0xc_identical": p[12:12 + msize] == m,
           "AllFile_offset": hex(file_at),
           "AllFile_identical": file_at >= 0 and p[file_at:file_at + fsize] == f}
    tail = {}
    for k in (1, 2):
        off = len(p) - k * BLOCK
        tail[f"end-{k}x128KiB"] = {"offset": hex(off), "magic_7b7b5a5a": p[off:off + 4] == b"{{ZZ"}
    out["tail_blocks"] = tail
    return out


def proinfo(path):
    p = open(path, "rb").read()[:1024]
    nz = [i for i, v in enumerate(p) if v]
    return {"product_info_nonzero": ranges(nz)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tree", required=True)
    ap.add_argument("--lib", required=True)
    ap.add_argument("--binregion")
    ap.add_argument("--proinfo")
    a = ap.parse_args()
    lib = Lib(a.lib)
    report = {
        "library": {k: lib.int(k) for k in (
            "g_i4CFG_File_Count", "g_i4CFG_File_Custom_Count", "iNvRamFileMaxLID",
            "iFileWIFILID", "iFileCustomWIFILID", "iFileBTAddrLID", "iFileAuxADCLID",
            "iFilePRODUCT_INFOLID", "g_Backup_File_Count", "g_Performance_File_Count",
            "nvram_misc_log_block_offset", "nvram_check_exist_block_offset")},
        "backup_to_binregion": lib.named_list("aBackupToBinRegion", lib.int("g_Backup_File_Count")),
        "record_caller": lib.named_list("aRecordCallerList", lib.int("g_RecordCaller_Count")),
        "ap_files": ap_files(lib, a.tree),
        "file_ver": file_ver(a.tree, lib),
        "allmap": allmap(a.tree),
    }
    if a.binregion:
        report["binregion"] = binregion(a.binregion, a.tree)
    if a.proinfo:
        report["proinfo"] = proinfo(a.proinfo)
    json.dump(report, sys.stdout, indent=1, sort_keys=True)
    print()


if __name__ == "__main__":
    main()
