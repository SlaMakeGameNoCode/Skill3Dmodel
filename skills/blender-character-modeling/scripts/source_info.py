"""Record source fingerprints and explicit generator metadata without saving prompts or author data."""
import re
import zlib
from contract import hash_file

LIMIT=2*1024*1024


def metadata(path):
    """Read PNG metadata blocks, or bounded header and trailer metadata on other formats."""
    with path.open("rb") as fp:
        if fp.read(8)!=b"\x89PNG\r\n\x1a\n":
            fp.seek(0)
            yield fp.read(LIMIT)
            if path.stat().st_size>LIMIT:
                fp.seek(-LIMIT,2)
                yield fp.read(LIMIT)
            return
        left=LIMIT
        while left>0:
            header=fp.read(8)
            if len(header)!=8 or header[4:]==b"IEND":
                break
            size=int.from_bytes(header[:4],"big")
            kind=header[4:]
            if kind not in (b"tEXt",b"iTXt",b"zTXt",b"caBX",b"eXIf") or size>left:
                fp.seek(size+4,1)
                continue
            block=fp.read(size)
            fp.read(4)
            left-=size+12
            head,_,data=block.partition(b"\0")
            if kind==b"zTXt" or (kind==b"iTXt" and data.startswith(b"\1")):
                try:
                    content=data[1:] if kind==b"zTXt" else data[2:].split(b"\0",2)[2]
                    block=head+b"\0"+zlib.decompressobj().decompress(content,LIMIT)
                except (zlib.error,IndexError):
                    continue
            yield block


def signal(path):
    for data in metadata(path):
        text=data.decode("utf-8","ignore").casefold()
        if re.search(r"(?:digitalsourcetype|digital-source-type).{0,240}(?:trainedalgorithmicmedia|compositewithtrainedalgorithmicmedia)",text,re.S):
            return "trained algorithmic media"
        if (("class_type" in text and any(s in text for s in ("ksampler","cliptextencode","checkpointloadersimple"))) or
                "steps:" in text and "sampler:" in text and "seed:" in text and "cfg scale:" in text):
            return "generation parameters"
        if re.search(r"(?:software|creator(?:tool)?|generator)[\s\0=\"':>]{1,15}(?:stable diffusion|comfyui|midjourney|dall[- ]?e|openai image|novelai)",text):
            return "generator attribution"
        if (re.search(r"\bjob\s+id\s*:\s*[0-9a-f]{4,}(?:-[0-9a-f]{4,})+\b",text)
                and re.search(r"(?:^|\s)--(?:ar|aspect)\s+\d+:\d+\b",text)
                and re.search(r"(?:^|\s)--(?:v|version|niji)\s+\d+(?:\.\d+)?\b",text)):
            return "Midjourney job parameters"
    return None


def inspect_sources(path,entries):
    results={}
    cache={}
    for row in entries:
        name=row.get("name",row["view"])
        file=path.parent/row["image"]
        if file not in cache:
            cache[file]=(hash_file(file),signal(file))
        sha,found=cache[file]
        results[name]=dict(sha256=sha,generator=found,role="auxiliary" if row["view"]=="other" else "measurement")
    auxiliary={r["sha256"] for n,r in results.items() if r["role"]=="auxiliary" and r["generator"]}
    for r in results.values():
        if r["role"]=="measurement" and r["sha256"] in auxiliary:
            r["generator"]="same file as a generated guide"
    return results


def verify_sources(sources,plan,approved):
    for name,row in sources.items():
        if row["role"]!="measurement" or not row["generator"]:
            continue
        quote=plan.get("source_designs",{}).get(name)
        if not approved("source",name,quote):
            from decisions import example
            raise ValueError(f"{name}: {row['generator']} detected. Put generated guides under view other. Only a verified user designation of the supplied design can make this a measurement source, e.g. {example('source',name)}")
