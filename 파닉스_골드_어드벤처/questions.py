"""초등 영어 5학년 김태은 지도서 5~12단원의 주요 어휘 중 파닉스 연습에 쓸 단어.
일부 보기는 소리 구별용으로 교과서 밖의 쉬운 단어를 포함합니다.
주요 정답 단어는 5~12단원 지도서 단어 또는 핵심 표현에 포함된 단어입니다.
"""

# kind: word (듣고 단어 고르기) / onset (첫소리 글자 찾기)
# first phonics에는 짧고 발음이 비교적 규칙적인 단어를 우선 배치.
QUESTIONS = [
    {"id": "e01", "lesson": 5, "level": "easy", "kind": "word", "word": "camp", "options": ["camp", "lamp", "cap", "come"], "tip": "camp는 c-a-m-p 순서로 읽어요."},
    {"id": "e02", "lesson": 5, "level": "easy", "kind": "word", "word": "shop", "options": ["shop", "ship", "chop", "stop"], "tip": "shop은 sh로 시작해요."},
    {"id": "e03", "lesson": 5, "level": "easy", "kind": "word", "word": "ski", "options": ["sky", "see", "ski", "sea"], "tip": "ski는 sk로 시작하고 끝이 i예요."},
    {"id": "e04", "lesson": 6, "level": "easy", "kind": "word", "word": "bed", "options": ["bad", "bid", "bed", "bud"], "tip": "bed의 가운데 모음은 e예요."},
    {"id": "e05", "lesson": 6, "level": "easy", "kind": "word", "word": "get", "options": ["got", "get", "gate", "gut"], "tip": "get은 g-e-t이에요."},
    {"id": "e06", "lesson": 7, "level": "easy", "kind": "word", "word": "beach", "options": ["bench", "beach", "peach", "batch"], "tip": "beach는 b로 시작하고 ea가 긴 /iː/ 소리를 내요."},
    {"id": "e07", "lesson": 7, "level": "easy", "kind": "word", "word": "movie", "options": ["movie", "move", "money", "music"], "tip": "movie는 m-o-v-i-e 순서예요."},
    {"id": "e08", "lesson": 8, "level": "easy", "kind": "word", "word": "math", "options": ["map", "match", "math", "mouth"], "tip": "math는 th로 끝나요."},
    {"id": "e09", "lesson": 8, "level": "easy", "kind": "word", "word": "art", "options": ["ant", "arm", "art", "are"], "tip": "art는 a-r-t예요."},
    {"id": "e10", "lesson": 12, "level": "easy", "kind": "word", "word": "bus", "options": ["bun", "bus", "bug", "but"], "tip": "bus는 b-u-s 순서로 읽어요."},
    {"id": "e11", "lesson": 10, "level": "easy", "kind": "word", "word": "bank", "options": ["bark", "bang", "bank", "back"], "tip": "bank는 b-a-n-k예요."},
    {"id": "e12", "lesson": 10, "level": "easy", "kind": "word", "word": "left", "options": ["lift", "left", "leaf", "late"], "tip": "left는 l-e-f-t예요."},
    {"id": "e13", "lesson": 11, "level": "easy", "kind": "word", "word": "cook", "options": ["cool", "book", "look", "cook"], "tip": "cook의 oo는 짧은 /ʊ/ 소리예요."},
    {"id": "e14", "lesson": 11, "level": "easy", "kind": "word", "word": "fly", "options": ["fly", "fry", "play", "flag"], "tip": "fly는 f-l-y예요."},
    {"id": "e15", "lesson": 12, "level": "easy", "kind": "word", "word": "trip", "options": ["trap", "tip", "trip", "drip"], "tip": "trip은 tr로 시작하고 가운데 i가 있어요."},
    {"id": "e16", "lesson": 12, "level": "easy", "kind": "word", "word": "stay", "options": ["say", "stay", "star", "step"], "tip": "stay는 st로 시작하고 ay로 끝나요."},

    {"id": "s01", "lesson": 5, "level": "easy", "kind": "onset", "word": "shop", "answer": "sh", "options": ["ch", "sh", "th", "st"], "tip": "shop의 첫소리는 sh예요."},
    {"id": "s02", "lesson": 5, "level": "easy", "kind": "onset", "word": "camp", "answer": "c", "options": ["g", "t", "c", "b"], "tip": "camp의 c는 /k/ 소리를 내요."},
    {"id": "s03", "lesson": 6, "level": "easy", "kind": "onset", "word": "get", "answer": "g", "options": ["c", "g", "j", "b"], "tip": "get은 g로 시작해요."},
    {"id": "s04", "lesson": 7, "level": "easy", "kind": "onset", "word": "beach", "answer": "b", "options": ["p", "d", "b", "t"], "tip": "beach는 b로 시작해요."},
    {"id": "s05", "lesson": 8, "level": "easy", "kind": "onset", "word": "math", "answer": "m", "options": ["n", "m", "p", "w"], "tip": "math는 m으로 시작해요."},
    {"id": "s06", "lesson": 9, "level": "easy", "kind": "onset", "word": "garden", "answer": "g", "options": ["g", "c", "j", "d"], "tip": "garden은 g로 시작해요."},
    {"id": "s07", "lesson": 10, "level": "easy", "kind": "onset", "word": "store", "answer": "st", "options": ["tr", "sh", "st", "ch"], "tip": "store는 st로 시작해요."},
    {"id": "s08", "lesson": 11, "level": "easy", "kind": "onset", "word": "cook", "answer": "c", "options": ["p", "b", "c", "t"], "tip": "cook은 글자 c로 시작해요. k도 같은 /k/ 소리를 낼 수 있어요."},
    {"id": "s09", "lesson": 12, "level": "easy", "kind": "onset", "word": "trip", "answer": "tr", "options": ["dr", "tr", "br", "cr"], "tip": "trip은 tr로 시작해요."},
    {"id": "s10", "lesson": 12, "level": "easy", "kind": "onset", "word": "stay", "answer": "st", "options": ["sh", "st", "sk", "sp"], "tip": "stay는 st로 시작해요."},

    {"id": "m01", "lesson": 5, "level": "mixed", "kind": "word", "word": "hiking", "options": ["hiding", "hiking", "hitting", "having"], "tip": "hiking은 hik-ing으로 나누어 볼 수 있어요."},
    {"id": "m02", "lesson": 6, "level": "mixed", "kind": "word", "word": "homework", "options": ["housework", "homework", "homeward", "homeroom"], "tip": "home + work로 이루어진 단어예요."},
    {"id": "m03", "lesson": 7, "level": "mixed", "kind": "word", "word": "soccer", "options": ["sugar", "soccer", "socks", "sister"], "tip": "soccer의 처음 부분은 soc이에요."},
    {"id": "m04", "lesson": 8, "level": "mixed", "kind": "word", "word": "science", "options": ["silence", "sentence", "science", "since"], "tip": "science는 sci로 시작해요."},
    {"id": "m05", "lesson": 8, "level": "mixed", "kind": "word", "word": "music", "options": ["museum", "music", "magic", "movie"], "tip": "music은 mu-sic 두 부분으로 나누어 볼 수 있어요."},
    {"id": "m06", "lesson": 9, "level": "mixed", "kind": "word", "word": "kitchen", "options": ["kitten", "kitchen", "chicken", "children"], "tip": "kitchen에는 tch처럼 /tʃ/ 소리를 나타내는 철자가 있어요."},
    {"id": "m07", "lesson": 9, "level": "mixed", "kind": "word", "word": "garden", "options": ["guard", "garden", "golden", "grand"], "tip": "garden은 gar-den으로 나누어 볼 수 있어요."},
    {"id": "m08", "lesson": 10, "level": "mixed", "kind": "word", "word": "bridge", "options": ["bride", "bright", "bridge", "brick"], "tip": "bridge는 br로 시작하고 dge로 끝나요."},
    {"id": "m09", "lesson": 10, "level": "mixed", "kind": "word", "word": "straight", "options": ["street", "straight", "strict", "stretch"], "tip": "straight의 앞부분 str을 확인해요."},
    {"id": "m10", "lesson": 11, "level": "mixed", "kind": "word", "word": "pilot", "options": ["pilot", "pillow", "plate", "planet"], "tip": "pilot은 pi-lot 두 부분으로 읽어요."},
    {"id": "m11", "lesson": 11, "level": "mixed", "kind": "word", "word": "doctor", "options": ["actor", "dollar", "doctor", "daughter"], "tip": "doctor의 첫소리는 /d/예요."},
    {"id": "m12", "lesson": 12, "level": "mixed", "kind": "word", "word": "winter", "options": ["winner", "winter", "water", "window"], "tip": "winter에는 nt 소리가 이어져요."},
    {"id": "m13", "lesson": 12, "level": "mixed", "kind": "word", "word": "coding", "options": ["coming", "cooking", "coding", "coating"], "tip": "coding은 cod-ing으로 나누어 볼 수 있어요."},
]

# 글자를 하나씩 조립하는 문제: 정답 조각 2~3개와 오답 조각 포함.
QUESTIONS += [
    {"id":"b01","lesson":12,"level":"easy","kind":"build","word":"bus","parts":["b","u","s"],"options":["b","u","s","a"],"tip":"b + u + s = bus"},
    {"id":"b02","lesson":6,"level":"easy","kind":"build","word":"bed","parts":["b","e","d"],"options":["b","e","d","a"],"tip":"b + e + d = bed"},
    {"id":"b03","lesson":5,"level":"easy","kind":"build","word":"shop","parts":["sh","o","p"],"options":["sh","o","p","ch"],"tip":"sh + o + p = shop"},
    {"id":"b04","lesson":11,"level":"easy","kind":"build","word":"cook","parts":["c","oo","k"],"options":["c","oo","k","ck"],"tip":"c + oo + k = cook"},
    {"id":"b05","lesson":12,"level":"easy","kind":"build","word":"trip","parts":["tr","i","p"],"options":["tr","i","p","dr"],"tip":"tr + i + p = trip"},
    {"id":"b06","lesson":8,"level":"easy","kind":"build","word":"math","parts":["m","a","th"],"options":["m","a","th","n"],"tip":"m + a + th = math"},
    {"id":"b07","lesson":10,"level":"easy","kind":"build","word":"bank","parts":["b","a","nk"],"options":["b","a","nk","d"],"tip":"b + a + nk = bank"},
    {"id":"b08","lesson":5,"level":"easy","kind":"build","word":"camp","parts":["c","am","p"],"options":["c","am","p","t"],"tip":"c + am + p = camp"},
    {"id":"b09","lesson":6,"level":"easy","kind":"build","word":"get","parts":["g","e","t"],"options":["g","e","t","a"],"tip":"g + e + t = get"},
    {"id":"b10","lesson":12,"level":"easy","kind":"build","word":"stay","parts":["st","ay"],"options":["st","ay","s","ai"],"tip":"st + ay = stay"},
]

BY_ID = {item["id"]: item for item in QUESTIONS}
assert len(BY_ID) == len(QUESTIONS)
assert all(len(item["options"]) == 4 for item in QUESTIONS)
assert all(len(set(item["options"])) == 4 for item in QUESTIONS)
assert all(item.get("answer", item["word"]) in item["options"] for item in QUESTIONS if item["kind"] != "build")
assert all("".join(item["parts"]) == item["word"] for item in QUESTIONS if item["kind"] == "build")
