"""Scope exceptions are explicit messages from the user, never inferences from a task or a tool result."""
from pathlib import Path
from contextlib import closing
import os
import re
import json
import unicodedata

# Only opt-in exception checks access local messages. Never scan another conversation.
def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def authored_lines(thread, after=0):
    if not thread or os.environ.get("T3CODE_THREAD_ID") != thread:
        return set()
    db = Path.home()/".t3"/"userdata"/"statev2.sqlite"
    if not db.is_file():
        return set()
    try:
        import sqlite3
    except ImportError:
        return set()
    from datetime import datetime
    result=set()
    try:
        with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True, timeout=1)) as connection:
            rows=connection.execute(
                "SELECT payload_json FROM orchestration_v2_projection_messages "
                "WHERE thread_id=? AND role='user' AND streaming=0 AND json_extract(payload_json,'$.createdBy')='user'",
                (thread,))
            for row, in rows:
                msg=json.loads(row)
                if msg.get("senderThreadId") or msg.get("threadId")!=thread or msg.get("createdBy")!="user":
                    continue
                when=datetime.fromisoformat(msg["createdAt"].replace("Z","+00:00")).timestamp()
                if when>=after:
                    lines=[normalize(line) for line in msg["text"].splitlines() if line.strip()]
                    # Never extract an isolated example from a question, quotation
                    # or condition. A batch must consist of decision lines only.
                    if len(lines)==1 or all(DIRECT.match(line) and not QUALIFIED.search(line) for line in lines):
                        result.update(lines)
    except (sqlite3.Error, ValueError, OSError, KeyError, TypeError, AttributeError):
        return set()
    return result


ALIASES={"mouth":"miệng","jaw":"hàm","chin":"cằm","nose":"mũi","ear":"tai","eye":"mắt","brow":"lông mày",
         "finger":"ngón tay","legs":"chân","hands":"bàn tay","arms":"cánh tay","feet":"bàn chân","hair":"tóc",
         "clothes":"quần áo","accessories":"phụ kiện","front":"trước","back":"sau","side":"nghiêng",
         "left":"trái","right":"phải","pupil":"con ngươi","iris":"mống mắt","lash":"lông mi","neck":"cổ",
         "hand":"bàn tay","foot":"bàn chân","arm":"cánh tay","leg":"chân"}
ACTIONS={"omit":r"(?:omit|skip|remove|leave out|bỏ|bỏ qua|loại bỏ|không cần)",
         "accept":r"(?:accept|approve|keep|chấp nhận|đồng ý|duyệt|giữ nguyên)",
         "primary":r"(?:use|prefer|choose|chọn|ưu tiên|lấy|dùng)",
         "source":r"(?:use|choose|chọn|dùng|lấy)"}
PREFIX={"omit":"the|phần|chi tiết","accept":"the|frame|vùng|khung|phần",
        "primary":"the|góc|view|ảnh|hình|mặt","source":"the|góc|view|ảnh|hình|mặt"}


DIRECT=re.compile(r"(?:(?:i|please|tôi|hãy|cho phép)\s+){0,2}(?:"+"|".join(ACTIONS.values())+r")\s+\S")
QUALIFIED=re.compile(r"[?:;]|(?<!\w)(?:nếu|khi nào|chưa|đừng|nhưng|ví dụ|trừ khi|không(?! cần )|if|unless|until|but|not|example)(?!\w)")


def subjects_for(target):
    name=normalize(target)
    subjects={name,ALIASES.get(name,name)}
    words=name.replace("_"," ").split()
    if len(words)==2 and words[0] in ("left","right") and words[1] in ALIASES:
        subjects.add(ALIASES[words[1]]+" "+ALIASES[words[0]])
    return subjects


def example(action,target):
    label=ALIASES.get(normalize(target),target)
    return {"omit":f"Bỏ {label} đi","accept":f"Đồng ý khung {label}",
            "primary":f"Lấy hình {label} làm chuẩn","source":f"Dùng góc {label} làm ảnh mẫu gốc"}[action]


def explicit(action,target,quote):
    """Only a complete affirmative action and the exact item, code or view."""
    if action not in ACTIONS or not isinstance(quote,str) or not isinstance(target,str) or not target.strip():
        return False
    line=normalize(quote).rstrip("!. ").strip()
    for label in subjects_for(target):
        subject=re.escape(label)
        if action=="omit":
            everyday=(r"(?:(?:ok|ừ|thôi|anh đồng ý|tôi đồng ý),? )?"
                      r"(?:bỏ(?: luôn)?|khỏi cần|không vẽ) (?:cái |phần |chi tiết )?"+subject+
                      r"(?: luôn| đi| cho tôi)?(?:,? (?:nhé|nha))?")
            if re.fullmatch(everyday,line):
                return True
        if action=="accept":
            frame=r"(?:khung )?"+subject
            if re.fullmatch(r"(?:ok |cho qua khung |bỏ qua khung )"+subject,line) or re.fullmatch(
                    frame+r" (?:ok|được rồi|chấp nhận được)",line):
                return True
        if action=="primary":
            angle=r"(?:góc|hình|ảnh|mặt) (?:phía |mặt )?"+subject
            if re.fullmatch(r"(?:theo |lấy |chọn |dùng )"+angle+r"(?: làm (?:chuẩn|gốc))?",line) or re.fullmatch(
                    angle+r" là chuẩn",line):
                return True
        pattern=(r"(?:(?:i|please|tôi|hãy|cho phép)\s+){0,2}"+ACTIONS[action]+
                 r"\s+(?:(?:"+PREFIX[action]+r")\s+){0,2}"+re.escape(label))
        if action=="primary":
            pattern+=r"(?: as (?:the )?primary(?: view)?| làm (?:góc |ảnh |hình )?chuẩn)?"
        if action=="source":
            pattern+=r"(?: as (?:my|the) (?:original|supplied) design| làm (?:ảnh |hình )?mẫu gốc)"
        if action=="omit":
            pattern+=r"(?: đi)?"
        if re.fullmatch(pattern+r"(?:,? (?:nhé|nha|please))?",line):
            return True
    return False


def view_option(target,quote):
    """A view label is meaningful only as a selected answer to a view choice."""
    if not isinstance(target,str) or not isinstance(quote,str):
        return False
    label=re.sub(r"\s*\((?:khuyến nghị|recommended)\)$","",normalize(quote))
    return any(label in {f"{word} {name}" for word in ("hình","góc","ảnh","mặt")}|{name+" view"}
               for name in subjects_for(target))


def confirmed(study,action,target,quote,brief,folder=None,*,context=None):
    short=action=="primary" and view_option(target,quote)
    if not (short or explicit(action,target,quote)) or normalize(quote)==normalize(brief):
        return False
    from decision_evidence import proof_for, sent_reply
    thread=study.get("request_thread")
    after=study.get("started_at",0)
    proof=proof_for(folder,study,action,target,normalize(quote),normalize(brief),context)
    if proof and proof.valid():
        return True
    if short or normalize(quote) not in authored_lines(thread,after):
        if not folder or not sent_reply(folder,thread,after,action,target,quote):
            return False
    if proof:
        proof.remember()
    return True


def observation(said):
    """Reject an empty line or bare praise. Topic and trait words are advisory."""
    from contract import valid_text
    if not valid_text(said,4):
        return False
    generic=set(re.findall(r"\w+",said.casefold())) <= set(
        "it this is all look looks seem seems fine great ok good here right correct now perfect very the same image picture everything nothing new "
        "đều tất cả đã đúng rồi hình ảnh ổn đẹp tốt như vậy ok mọi thứ ở đây".split())
    return not generic


def review_signature(text,plan,runs):
    """Prevent filling Reviews with the same sentence after replacing names or run numbers."""
    ignore=set(plan.get("parts",{}))|set(plan.get("items",{}))|set(runs)
    result=normalize(text)
    for label in sorted(ignore,key=len,reverse=True):
        result=re.sub(r"(?<!\w)"+re.escape(normalize(label))+r"(?!\w)"," ",result)
    return tuple(re.findall(r"[^\W\d_]+",result))


# Advisory vocabulary only. Written observations never replace captured visual evidence.
SUBJECTS=set("""
head face hair crown nape fringe lock locks bang bangs forehead jaw chin cheek nose neck iris pupil pupils eyes eye
brow brows lash lashes lip lips mouth ear ears earring earrings arm arms elbow elbows hand hands palms fingers wrist
leg legs ankle knee knees calf heel toe toes foot feet shoulder cuff trunk waist hip hem dress skirt shirt sleeve
belt band strap button shoe shoes cloth collar seam pendant pendants skin lid tip edges edge surface surfaces
rim line lines border borders loop loops contour contours outline silhouette axis profile wire wires mesh vertices
vertex triangle triangles quad quads faces cage joint bone bones uv texture material materials normal normals shadow
markings foreground backing width height depth angle gap center stroke boundary boundaries overlap model fold crest visor stem
đầu mặt tóc trán cằm hàm má mũi cổ mắt miệng môi mày tai vai tay khuỷu ngón chân gối gót eo hông áo váy đai nút
cúc khóa giày da nếp khuyên ngực viền nét mép cạnh góc bề khối lưới đỉnh xương khớp đường mảng vải bóng màu
""".split())
OBSERVATIONS=set("""
above below beneath under between across behind outside inside inward outward apart through overlaps overhangs
hides covers joins touches wraps aligns align centered centre aligned reaches ends narrows narrow narrower tapers
taper wider wide flared long short straight curved rounded round smooth triangular square rectangular horizontal
vertical broad small sharp visible separate split distinct flat raised deep low upper lower asymmetric tilted
contrasts offset thickness dense intact preserves keeps sits fits projected projects matching equal bends clips
intersects exposed hidden touching separated lower thicker pointed thin thick sloped parallel open closed even
trên dưới bên trước sau trái phải giữa trong ngoài sát chạm lệch nằm khớp tách che giao nối cắt nghiêng đều
cong tròn nhọn thẳng phẳng mỏng dày hẹp rộng dài ngắn cao thấp nổi chìm khép hở ôm thấy thiếu lộ thuôn kín rõ
""".split())


def grounded_review(text,plan):
    words=set(re.findall(r"[^\W_]+",normalize(text)))
    terms=set()
    for label in (*plan.get("parts",{}),*plan.get("items",{})):
        terms.update(w for w in re.findall(r"[^\W\d_]+",normalize(label)) if len(w)>1)
    subjects=words&(SUBJECTS|terms)
    traits=words&OBSERVATIONS
    measured=bool(re.search(r"\d+(?:[.,]\d+)?\s*(?:mm|cm|px|%|°|pixels?)",text,re.I))
    return bool(subjects and (measured or traits and len(subjects|traits)>=2))
