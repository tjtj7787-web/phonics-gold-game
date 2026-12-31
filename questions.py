"""5·6학년 공용 파닉스 음성-철자 게임용 문항 150개.

수준별 50문제(단어 듣고 찾기 34, 첫소리 철자 고르기 8, 소리 조각 조립 8).
5학년 지도서 5~12단원, 6학년 지도서 10단원의 일부 단어와
기초 파닉스 지도를 위한 공통 연습 단어를 함께 사용한다.
학년별 교과서 전체 범위의 공식 문항이 아니라 수준별 연습문제이다.
"""
from __future__ import annotations

QUESTIONS: list[dict] = []


def add_words(level: str, rows: str, prefix: str) -> None:
    for i, line in enumerate(rows.strip().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        word, distractors, tip = [s.strip() for s in line.split('|')]
        other = [x.strip() for x in distractors.split(',')]
        options = [word, *other]
        assert len(options) == 4 and len(set(options)) == 4, (level, word)
        QUESTIONS.append({"id": f"{prefix}w{i:02d}", "level": level,
                          "kind": "word", "word": word, "options": options, "tip": tip})


def add_onsets(level: str, rows: str, prefix: str) -> None:
    for i, line in enumerate(rows.strip().splitlines(), 1):
        if not line.strip():
            continue
        word, correct, distractors, tip = [s.strip() for s in line.split('|')]
        options = [correct, *[x.strip() for x in distractors.split(',')]]
        assert len(options) == 4 and len(set(options)) == 4, (word, options)
        QUESTIONS.append({"id": f"{prefix}o{i:02d}", "level": level,
                          "kind": "onset", "word": word, "answer": correct,
                          "options": options, "tip": tip})


def add_builds(level: str, rows: str, prefix: str) -> None:
    for i, line in enumerate(rows.strip().splitlines(), 1):
        if not line.strip():
            continue
        word, parts, distractor, tip = [s.strip() for s in line.split('|')]
        parts = [p.strip() for p in parts.split(',')]
        assert 2 <= len(parts) <= 3
        options = [*parts, *[x.strip() for x in distractor.split(',')]]
        assert len(options) == 4 and len(set(options)) == 4, (word, options)
        assert "".join(parts) == word
        QUESTIONS.append({"id": f"{prefix}b{i:02d}", "level": level,
                          "kind": "build", "word": word, "parts": parts,
                          "options": options, "tip": tip})


# 초급: 규칙적인 짧은 모음(CVC), 기본 첫소리와 글자 조합.
add_words("beginner", """
cat | cap,cut,cot | c-a-t의 짧은 a 소리를 들어요.
cap | cat,cup,cop | 끝소리는 p예요.
map | mop,man,mat | 가운데 짧은 a 소리를 확인해요.
bag | big,bug,beg | bag의 a는 짧은 모음이에요.
fan | fin,fun,pan | f-a-n의 소리를 합쳐요.
hat | hot,hit,had | hat와 hot의 모음이 달라요.
jam | gem,ham,job | j-a-m 소리를 차례로 들어요.
van | fan,ven,man | van의 첫소리는 /v/예요.
bed | bad,bid,bud | b-e-d의 짧은 e 소리를 들어요.
pen | pan,pin,pun | pen의 가운데 모음은 e예요.
ten | tan,tin,ton | ten의 e 소리를 확인해요.
red | rid,rod,rat | red는 짧은 e로 읽어요.
hen | hand,ham,pen | hen은 h-e-n이에요.
net | nut,not,nap | net의 끝 글자는 t예요.
get | got,gut,gate | g-e-t을 이어서 읽어요.
pig | peg,pug,pit | pig는 짧은 i 소리예요.
pin | pen,pan,pun | pin의 가운데 모음은 i예요.
sit | sat,set,sip | sit의 끝소리는 t예요.
six | sick,fix,sit | six의 마지막 글자는 x예요.
big | bag,beg,bug | big의 짧은 i 소리를 들어요.
win | wan,when,wing | w-i-n을 이어 읽어요.
dog | dig,dug,dot | dog의 가운데 모음은 o예요.
log | leg,lug,lock | log의 끝소리는 g예요.
hot | hat,hit,hop | hot의 짧은 o 소리를 확인해요.
fox | fix,box,fog | fox의 시작 소리는 f예요.
box | bus,fox,boss | box는 b-o-x예요.
pot | pat,pet,put | pot의 가운데 모음은 o예요.
sun | sum,sin,sat | sun의 u는 짧은 모음 소리예요.
bus | boss,buzz,bun | bus는 b-u-s예요.
run | ran,ring,rug | run의 짧은 u 소리를 확인해요.
cup | cap,coop,cut | cup의 끝소리는 p예요.
cut | cat,cot,cub | cut의 끝소리는 t예요.
mud | mad,mid,mug | mud의 가운데 u를 들어요.
fun | fan,fin,fen | fun은 f-u-n이에요.
""", "b")
add_onsets("beginner", """
cat | c | p,b,t | cat는 /k/ 소리로 시작해요.
bus | b | p,d,t | bus의 첫소리는 /b/예요.
sun | s | sh,ch,th | sun의 첫소리는 /s/예요.
dog | d | t,b,g | dog의 첫소리는 /d/예요.
van | v | f,w,s | van의 첫소리는 /v/예요.
pig | p | b,d,t | pig의 첫소리는 /p/예요.
red | r | l,w,d | red의 첫소리는 /r/예요.
hat | h | f,m,p | hat의 첫소리는 /h/예요.
""", "b")
add_builds("beginner", """
bus | b,u,s | a | b / u / s 소리를 차례로 이어 보세요.
bed | b,e,d | a | b / e / d를 합쳐요.
sun | s,u,n | a | s / u / n을 합쳐요.
map | m,a,p | t | m / a / p를 합쳐요.
get | g,e,t | a | g / e / t를 합쳐요.
cup | c,u,p | o | c / u / p를 합쳐요.
cat | c,a,t | o | c / a / t를 합쳐요.
win | w,i,n | e | w / i / n을 합쳐요.
""", "b")

# 중급: sh/ch/th/wh, 자음군, 이중모음, 장모음(silent e).
add_words("intermediate", """
shop | ship,chop,stop | shop의 sh 소리와 짧은 o를 들어요.
ship | shop,chip,sheep | ship의 가운데 모음은 짧은 i예요.
chop | shop,chip,stop | chop의 ch 소리를 확인해요.
chip | ship,chop,cheap | chip의 첫소리는 ch예요.
fish | dish,finish,fit | fish의 마지막은 sh 소리예요.
dish | fish,dash,ditch | dish의 끝은 sh예요.
wish | wash,which,with | wish에는 짧은 i와 sh가 있어요.
chat | cat,chart,chip | chat는 ch로 시작해요.
chin | chain,thin,chick | chin의 첫소리는 ch예요.
much | match,march,munch | much는 끝에 ch 소리가 나요.
bath | bat,batch,path | bath의 끝소리는 th예요.
math | match,mouth,mat | math의 끝에 th가 있어요.
thin | tin,then,thing | thin은 무성 th 소리로 시작해요.
this | these,thin,thus | this와 thin의 모음이 달라요.
that | chat,than,thick | that은 th로 시작해요.
when | win,whine,then | when의 끝소리는 n이에요.
what | when,wet,wait | what의 소리를 듣고 철자를 골라요.
white | while,wide,write | white에는 wh와 긴 i가 있어요.
whale | wheel,while,wall | whale의 a_e는 긴 a 소리예요.
blue | blow,blur,black | blue에는 긴 /uː/ 소리가 있어요.
black | block,blank,back | black은 bl로 시작해요.
green | grin,grain,gray | green의 ee는 긴 /iː/ 소리예요.
swim | swing,swam,swum | swim은 sw로 시작해요.
stop | step,shop,spot | stop은 st로 시작해요.
trip | trap,drip,trick | trip은 tr로 시작해요.
train | trail,rain,brain | train의 ai는 긴 a 소리예요.
smile | small,smell,smiling | smile은 긴 i를 포함해요.
skate | state,scale,skirt | skate는 sk로 시작하고 a_e가 있어요.
plane | plan,plate,plant | plane에는 긴 a 소리가 있어요.
cake | cat,make,coke | cake의 a_e가 긴 a 소리를 내요.
bike | back,like,big | bike의 i_e가 긴 i 소리를 내요.
home | hope,hum,horn | home의 o_e가 긴 o 소리를 내요.
rain | run,ran,ring | rain의 ai는 긴 a 소리예요.
boat | boot,beat,bought | boat의 oa는 긴 o 소리를 내요.
""", "m")
add_onsets("intermediate", """
shop | sh | ch,th,st | shop의 sh는 /ʃ/ 소리예요.
chop | ch | sh,th,st | chop의 ch는 /tʃ/ 소리예요.
thin | th | sh,ch,wh | thin의 th는 /θ/ 소리예요.
whale | wh | sh,ch,th | whale은 wh로 시작해요.
train | tr | dr,br,cr | train은 tr로 시작해요.
smile | sm | sn,sl,st | smile은 sm으로 시작해요.
skate | sk | st,sp,sh | skate는 sk로 시작해요.
swim | sw | st,sm,sl | swim은 sw로 시작해요.
""", "m")
add_builds("intermediate", """
shop | sh,o,p | ch | sh / o / p를 합쳐요.
fish | f,i,sh | ch | f / i / sh를 합쳐요.
chop | ch,o,p | sh | ch / o / p를 합쳐요.
swim | sw,i,m | sm | sw / i / m을 합쳐요.
stop | st,o,p | sp | st / o / p를 합쳐요.
train | tr,ai,n | dr | tr / ai / n을 합쳐요.
plane | pl,a,ne | bl | pl / a / ne를 이어 읽어요.
cake | c,a,ke | t | cake의 끝 e는 앞의 모음을 길게 읽게 해요.
""", "m")

# 고급: 다음절 단어, 자음군, 복잡한 철자/소리 대응, 6학년 단어 포함.
add_words("advanced", """
airplane | airport,airline,airship | airplane은 air + plane이에요.
painted | pointed,panted,planted | painted는 paint + ed예요.
picture | pitcher,mixture,pictures | picture의 pic과 ture를 나누어 읽어요.
tower | towel,power,flower | tower와 towel의 끝소리가 달라요.
music | museum,magic,mouse | music은 mu-sic으로 나누어 봐요.
animals | animal,annual,angles | animals의 마지막은 복수형 s예요.
helped | held,helping,helmet | helped에는 help + ed가 있어요.
studied | studies,student,study | studied는 study의 과거형이에요.
wrote | write,wrong,rope | wrote는 wr이 /r/ 소리로 시작해요.
built | belt,build,bolt | built의 마지막은 lt예요.
science | silence,since,sentence | science에는 sci 소리가 있어요.
scientist | science,silent,dentist | scientist는 sci-en-tist로 나누어 봐요.
library | liberty,laboratory,lively | library는 lib-ra-ry로 나누어 봐요.
teacher | teaching,cheater,texture | teacher에는 teach + er가 있어요.
doctor | actor,dollar,daughter | doctor는 doc-tor로 나누어 읽어요.
winter | winner,water,window | winter는 win-ter로 나누어 봐요.
garden | guardian,golden,grand | garden은 gar-den으로 나누어 읽어요.
kitchen | kitten,chicken,catcher | kitchen에는 tch처럼 /tʃ/ 소리가 있어요.
bridge | bride,brick,bright | bridge의 끝은 dge예요.
straight | street,stretch,strict | straight는 str로 시작해요.
beautiful | beauty,butterfly,bountiful | beautiful은 beau-ti-ful로 나누어 봐요.
dangerous | danger,dinosaur,dancing | dangerous는 dan-ger-ous로 나누어 읽어요.
adventure | inventor,adventurous,advertise | adventure의 마지막은 ture예요.
chocolate | charcoal,challenge,chop | chocolate는 choc-o-late로 나누어 봐요.
photograph | photographer,paragraph,phonics | photograph의 ph는 /f/ 소리예요.
elephant | elegant,element,excellent | elephant의 ph는 /f/ 소리예요.
computer | commuter,compare,compete | computer는 com-pu-ter로 나누어 읽어요.
mountain | fountain,mountainous,maintain | mountain의 ou 소리를 들어요.
thunder | tinder,under,Thursday | thunder는 th로 시작해요.
together | tomorrow,teacher,tiger | together는 to-geth-er로 나누어 봐요.
different | difficult,difference,distant | different는 dif-fer-ent로 나누어 읽어요.
remember | member,December,return | remember는 re-mem-ber로 나누어 읽어요.
important | import,impossible,immigrant | important는 im-por-tant로 나누어 봐요.
yesterday | Saturday,tomorrow,Thursday | yesterday는 yes-ter-day로 나누어 읽어요.
""", "a")
add_onsets("advanced", """
straight | str | spr,scr,st | straight는 str로 시작해요.
spring | spr | str,spl,scr | spring은 spr로 시작해요.
splash | spl | spr,str,sl | splash는 spl로 시작해요.
scream | scr | spr,str,sk | scream은 scr로 시작해요.
thunder | th | ch,sh,st | thunder의 시작은 th예요.
photograph | ph | ch,th,sh | photograph의 ph는 /f/ 소리를 내요.
chocolate | ch | sh,th,st | chocolate는 ch로 시작해요.
scientist | sc | sk,ch,th | scientist의 sc는 /s/ 소리를 나타내요.
""", "a")
add_builds("advanced", """
airplane | air,plane | ear,plain | air + plane을 합쳐요.
picture | pic,ture | pit,cher | pic + ture를 이어 보세요.
painted | paint,ed | point,id | paint + ed를 합쳐요.
scientist | sci,en,tist | sen | sci / en / tist를 조립해요.
beautiful | beau,ti,ful | boo | beau / ti / ful을 이어 보세요.
computer | com,pu,ter | per | com / pu / ter를 합쳐요.
important | im,por,tant | port | im / por / tant를 이어 보세요.
photograph | pho,to,graph | phone | pho / to / graph를 합쳐요.
""", "a")

BY_ID = {q["id"]: q for q in QUESTIONS}
LEVEL_LABELS = {"beginner": "초급", "intermediate": "중급", "advanced": "고급"}
COUNTS = {level: sum(q["level"] == level for q in QUESTIONS) for level in LEVEL_LABELS}
assert len(BY_ID) == len(QUESTIONS) == 150, (len(QUESTIONS), COUNTS)
assert COUNTS == {"beginner": 50, "intermediate": 50, "advanced": 50}, COUNTS
assert all(len(q["options"]) == 4 and len(set(q["options"])) == 4 for q in QUESTIONS)
assert all(q.get("answer", q["word"]) in q["options"] for q in QUESTIONS if q["kind"] != "build")
assert all("".join(q["parts"]) == q["word"] for q in QUESTIONS if q["kind"] == "build")
