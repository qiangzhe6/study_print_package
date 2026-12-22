"""Deterministic original supplemental content for coverage gaps.

All content generated here is labelled ``原创生成`` by the seeding service and
never claims to be excerpted from a textbook.  Generators are pure functions
keyed by grade/semester/slot so repeated seeding is idempotent.
"""

from __future__ import annotations

import random

from app.curriculum import english_data

SUBJECT_LABELS = {
    1: "一年级",
    2: "二年级",
    3: "三年级",
    4: "四年级",
    5: "五年级",
    6: "六年级",
}

# ---------------------------------------------------------------------------
# Chinese reading passages
# ---------------------------------------------------------------------------

_CHINESE_READING_TEMPLATES = [
    {
        "title": "早晨的公园",
        "genre": "记叙文",
        "body": (
            "周末的早晨，明明和爷爷来到公园。太阳刚刚升起，湖面上闪着金光。"
            "几位老人在柳树下打太极拳，几个小朋友在草地上放风筝。"
            "明明看见一只小鸟落在枝头，轻轻地唱起歌来，他高兴地对爷爷说：“公园的早晨真美啊！”"
        ),
        "questions": [
            ("明明和谁一起去公园？", "爷爷。", "短文第一句写明“明明和爷爷来到公园”。"),
            ("老人们在做什么？", "在柳树下打太极拳。", "第二句写到“几位老人在柳树下打太极拳”。"),
            ("明明为什么很高兴？", "因为公园的早晨很美。", "从明明说的“公园的早晨真美啊”可以看出来。"),
        ],
    },
    {
        "title": "小兔的雨伞",
        "genre": "童话",
        "body": (
            "下雨了，小兔拿着一片大荷叶当雨伞往家走。路上，它看见小鸡在雨中着急地跑。"
            "小兔连忙把荷叶举到小鸡头上，说：“我们一起走吧！”"
            "小鸡感激地说：“谢谢你，小兔！”雨停了，天空出现了一道美丽的彩虹。"
        ),
        "questions": [
            ("小兔用什么当雨伞？", "一片大荷叶。", "短文第一句写到小兔拿一片大荷叶当雨伞。"),
            ("小兔看见谁在雨中跑？", "小鸡。", "第二句写明“它看见小鸡在雨中着急地跑”。"),
            ("短文告诉我们要做一个怎样的人？", "要乐于助人、关心别人。", "小兔把荷叶举到小鸡头上，体现了乐于助人的品质。"),
        ],
    },
    {
        "title": "蚂蚁搬家",
        "genre": "说明文",
        "body": (
            "晴朗的下午，草丛里有一群蚂蚁排着长长的队伍在搬家。它们有的背着白色的卵，"
            "有的抬着食物，谁也不偷懒。人们常说：“蚂蚁搬家蛇过道，大雨不久就来到。”"
            "原来，蚂蚁能感觉到空气湿度的变化，所以赶在大雨前把家搬到高处。"
        ),
        "questions": [
            ("蚂蚁在做什么？", "排着长队搬家。", "短文第一句直接交代蚂蚁在搬家。"),
            ("蚂蚁为什么赶在大雨前搬家？", "因为它们能感觉到空气湿度的变化，要把家搬到高处。", "最后一句给出了原因。"),
            ("从短文中你学到了什么知识？", "蚂蚁能预知天气变化，大雨前会往高处搬家。", "结合短文最后一句和生活谚语回答。"),
        ],
    },
    {
        "title": "秋天的果园",
        "genre": "写景",
        "body": (
            "秋天到了，果园里一片丰收的景象。苹果红彤彤的，像一个个小灯笼挂满枝头；"
            "梨子黄澄澄的，把树枝都压弯了腰；葡萄紫莹莹的，一串串晶莹透亮。"
            "农民伯伯提着篮子采摘果子，脸上露出了幸福的笑容。"
        ),
        "questions": [
            ("果园里有哪些水果成熟了？", "苹果、梨子和葡萄。", "短文第二句依次写了苹果、梨子和葡萄。"),
            ("文中把苹果比作什么？", "小灯笼。", "“苹果红彤彤的，像一个个小灯笼”把苹果比作小灯笼。"),
            ("农民伯伯的心情怎样？", "非常幸福、高兴。", "从“脸上露出了幸福的笑容”可以体会到。"),
        ],
    },
    {
        "title": "小乌鸦学本领",
        "genre": "寓言",
        "body": (
            "小乌鸦看见老鹰在天空中飞得又高又稳，十分羡慕，就决定向老鹰学飞翔。"
            "它每天早早起来练习，摔倒了就爬起来继续飞。一个月后，小乌鸦终于能飞过小山坡了。"
            "它明白了：只要坚持练习，就一定能学会本领。"
        ),
        "questions": [
            ("小乌鸦向谁学飞翔？", "老鹰。", "短文第一句写明小乌鸦决定向老鹰学飞翔。"),
            ("小乌鸦跌倒后是怎么做的？", "爬起来继续飞。", "第二句写到“摔倒了就爬起来继续飞”。"),
            ("这个故事告诉我们什么道理？", "只要坚持练习，就一定能学会本领。", "最后一句点明了故事的道理。"),
        ],
    },
    {
        "title": "我学会了骑车",
        "genre": "日记",
        "body": (
            "X月X日  星期六  晴\n今天，爸爸教我骑自行车。刚开始，我总是掌握不好平衡，车子东摇西晃，"
            "还摔了一跤。爸爸鼓励我说：“别着急，眼睛看前方，脚下慢慢蹬。”我照着爸爸的话去做，"
            "试了几次，终于能骑出去了。我开心得跳了起来。"
        ),
        "questions": [
            ("这篇日记写的是什么事？", "爸爸教“我”骑自行车。", "日记第一句就交代了事情。"),
            ("爸爸是怎样鼓励“我”的？", "别着急，眼睛看前方，脚下慢慢蹬。", "文中直接引用了爸爸的话。"),
            ("“我”学会骑车后的心情怎样？", "非常开心。", "从“我开心得跳了起来”可以看出。"),
        ],
    },
    {
        "title": "我的同桌",
        "genre": "写人",
        "body": (
            "我的同桌叫小雨，她有一双明亮的眼睛和一头乌黑的短发。小雨学习特别认真，"
            "上课总是专心听讲，积极举手发言。她还很热心，同桌忘带尺子时，她总会马上借给我。"
            "我很高兴能有这样一个好同桌。"
        ),
        "questions": [
            ("小雨的外貌有什么特点？", "有一双明亮的眼睛和一头乌黑的短发。", "短文第一句描写了小雨的外貌。"),
            ("小雨在学习上表现怎样？", "学习认真，上课专心听讲，积极举手发言。", "第二句具体写了小雨的学习表现。"),
            ("从哪些地方可以看出小雨很热心？", "同桌忘带尺子时，她总会马上借给同桌。", "第三句用借尺子的事例表现她的热心。"),
        ],
    },
    {
        "title": "小水滴旅行",
        "genre": "童话",
        "body": (
            "我是一滴小水滴，住在大海里。太阳照着我，我觉得身子越来越轻，慢慢变成了水蒸气，"
            "飞到了天空中。我和许多小伙伴聚在一起，变成了一朵白云。"
            "风一吹，我们变冷了，又变成了雨点落回大地，滋润了花草树木。"
        ),
        "questions": [
            ("小水滴是怎样飞上天空的？", "被太阳晒后变成水蒸气飞上天空。", "短文第二句说明了小水滴变成水蒸气的过程。"),
            ("小水滴和伙伴聚在一起变成了什么？", "一朵白云。", "第三句写到“变成了一朵白云”。"),
            ("小水滴落回大地有什么作用？", "滋润花草树木。", "最后一句点明了作用。"),
        ],
    },
    {
        "title": "向日葵",
        "genre": "说明文",
        "body": (
            "向日葵是一种高大的植物。春天，人们把种子种进土里，过几天就长出嫩芽。"
            "夏天，向日葵开出金黄色的花盘。有趣的是，它的花盘总是朝着太阳的方向转动。"
            "秋天，花盘里结满了葵花籽，可以榨油，也可以炒熟后食用。"
        ),
        "questions": [
            ("向日葵在什么季节开花？", "夏天。", "短文第三句写到“夏天，向日葵开出金黄色的花盘”。"),
            ("向日葵的花盘有什么有趣的特点？", "总是朝着太阳的方向转动。", "文中“有趣的是”后面直接说明了特点。"),
            ("葵花籽有什么用途？", "可以榨油，也可以炒熟后食用。", "最后一句列出了葵花籽的用途。"),
        ],
    },
    {
        "title": "一次手工课",
        "genre": "记叙文",
        "body": (
            "星期五下午，我们上了一节有趣的手工课。老师教我们用彩纸折小船。"
            "我先把纸对折，再折出两个角，最后把纸撑开，一只漂亮的小船就做好了。"
            "看着自己的作品，我心里美滋滋的。"
        ),
        "questions": [
            ("手工课上老师教大家做什么？", "用彩纸折小船。", "短文第二句写明老师教大家用彩纸折小船。"),
            ("“我”是怎样折小船的？", "先把纸对折，再折出两个角，最后把纸撑开。", "第三句按顺序写了折纸的过程。"),
            ("“我”做好小船后心情怎样？", "心里美滋滋的，很高兴。", "最后一句写出“我心里美滋滋的”。"),
        ],
    },
]


def chinese_reading_supplement(slot: int, grade: int, semester: str) -> dict:
    """Return one original Chinese reading passage for ``slot`` (0-based)."""
    base = _CHINESE_READING_TEMPLATES[slot % len(_CHINESE_READING_TEMPLATES)]
    index = slot % len(_CHINESE_READING_TEMPLATES)
    cycle = slot // len(_CHINESE_READING_TEMPLATES)
    title = f"{base['title']}（{index + 2}）" if cycle == 0 else f"{base['title']}（{index + 2}-{cycle + 1}）"
    return {
        "title": title,
        "genre": base["genre"],
        "body": base["body"],
        "questions": list(base["questions"]),
    }


# ---------------------------------------------------------------------------
# English reading passages
# ---------------------------------------------------------------------------

_EN_NAMES = ["Lily", "Tom", "Amy", "Jack", "Lucy", "Mike", "Sarah", "Ben", "Anna", "Peter"]
_EN_COLOURS = ["red", "blue", "green", "yellow", "orange", "purple", "pink", "white"]
_EN_ANIMALS = ["cat", "dog", "panda", "rabbit", "bird", "monkey", "tiger", "duck"]
_EN_FOODS = ["apples", "bananas", "bread", "rice", "noodles", "eggs", "milk", "fish"]
_EN_SUBJECTS = ["Chinese", "maths", "English", "music", "art", "PE", "science"]
_EN_PLACES = ["park", "zoo", "library", "farm", "school", "cinema", "museum"]
_EN_ACTIVITIES = ["read books", "play football", "draw pictures", "sing songs", "fly a kite", "ride a bike"]


def english_reading_supplement(slot: int, grade: int, semester: str) -> dict:
    """Return one original English reading passage with three questions."""
    key = f"{grade}{'A' if semester == '上册' else 'B'}"
    rng = random.Random(f"en-read|{key}|{slot}")
    name = _EN_NAMES[(slot + grade) % len(_EN_NAMES)]
    name2 = _EN_NAMES[(slot + grade + 3) % len(_EN_NAMES)]
    colour = rng.choice(_EN_COLOURS)
    animal = rng.choice(_EN_ANIMALS)
    food = rng.choice(_EN_FOODS)
    subject = rng.choice(_EN_SUBJECTS)
    place = rng.choice(_EN_PLACES)
    activity = rng.choice(_EN_ACTIVITIES)
    morning_time = rng.choice(["seven", "seven thirty", "six", "eight"])
    age = rng.choice(["seven", "eight", "nine", "ten", "eleven", "twelve"])
    kind = slot % 10

    if kind == 0:
        title = f"{name}'s Day"
        body = (
            f"Hello! I am {name}. I am {age} years old. I get up at {morning_time} every day. "
            f"I go to school at eight. My favourite subject is {subject}. "
            f"After school, I like to {activity} with my friends."
        )
        questions = [
            {"question": f"How old is {name}?", "answer": f"{age.capitalize()} years old." if grade <= 2 else f"{name} is {age} years old.", "explanation": "The second sentence gives the age.", "options": None},
            {"question": f"What is {name}'s favourite subject?", "answer": f"{subject}.", "explanation": "The text says the favourite subject directly.", "options": [f"A. {subject}.", f"B. {rng.choice(_EN_SUBJECTS)}.", f"C. {rng.choice(_EN_SUBJECTS)}."]},
            {"question": "What does the writer like to do after school?", "answer": f"To {activity} with friends.", "explanation": "The last sentence tells us the after-school activity.", "options": None},
        ]
        genre = "记叙文"
    elif kind == 1:
        title = f"{name}'s Family"
        job = rng.choice(["doctor", "teacher", "driver", "farmer", "worker", "nurse"])
        title = f"{name}'s Family"
        body = (
            f"There are four people in {name}'s family. Her father is a {job}. "
            f"Her mother likes cooking {food}. {name}'s brother is a student. "
            f"They often go to the {place} together at the weekend."
        )
        questions = [
            {"question": f"How many people are there in {name}'s family?", "answer": "Four.", "explanation": "The first sentence says there are four people.", "options": ["A. Three.", "B. Four.", "C. Five."]},
            {"question": f"What does {name}'s mother like doing?", "answer": f"Cooking {food}.", "explanation": "The third sentence gives the mother's hobby.", "options": None},
            {"question": "Where do they often go at the weekend?", "answer": f"To the {place}.", "explanation": "The last sentence names the place.", "options": None},
        ]
        genre = "记叙文"
    elif kind == 2:
        title = f"My {animal.capitalize()}"
        body = (
            f"I have a pet {animal}. Its name is {name2}. It is {colour} and very cute. "
            f"It likes eating {food}. Every evening, I play with it in the {place}. "
            f"I love my {animal} very much."
        )
        questions = [
            {"question": f"What pet does the writer have?", "answer": f"A {animal}.", "explanation": "The first sentence names the pet.", "options": [f"A. A {animal}.", f"B. A {rng.choice(_EN_ANIMALS)}.", f"C. A {rng.choice(_EN_ANIMALS)}."]},
            {"question": f"What colour is the pet?", "answer": f"It is {colour}.", "explanation": "The text describes the pet's colour.", "options": None},
            {"question": f"What does the pet like eating?", "answer": f"{food.capitalize()}.", "explanation": "The third sentence says what it likes eating.", "options": None},
        ]
        genre = "写物"
    elif kind == 3:
        title = f"A Day at the {place.capitalize()}"
        body = (
            f"Last Sunday, {name} and {name2} went to the {place}. "
            f"They saw many interesting things there. At noon, they ate {food} for lunch. "
            f"In the afternoon, they {activity} happily. They had a good time."
        )
        questions = [
            {"question": "When did they go out?", "answer": "Last Sunday.", "explanation": "The first sentence tells the time.", "options": None},
            {"question": f"What did they eat for lunch?", "answer": f"{food.capitalize()}.", "explanation": "The third sentence mentions the lunch.", "options": [f"A. {food.capitalize()}.", f"B. {rng.choice(_EN_FOODS).capitalize()}.", f"C. {rng.choice(_EN_FOODS).capitalize()}."]},
            {"question": "Did they have a good time?", "answer": "Yes, they did.", "explanation": "The last sentence says they had a good time.", "options": None},
        ]
        genre = "记叙文"
    elif kind == 4:
        title = "My School"
        body = (
            f"My school is big and beautiful. There is a library and a playground in it. "
            f"I like the library because I can read many books there. "
            f"My favourite subject is {subject}. After class, I often {activity} on the playground with {name}."
        )
        questions = [
            {"question": "What places are in the school?", "answer": "A library and a playground.", "explanation": "The second sentence lists the places.", "options": None},
            {"question": "Why does the writer like the library?", "answer": "Because they can read many books there.", "explanation": "The third sentence gives the reason.", "options": ["A. It is big.", "B. They can read many books there.", "C. It is near the playground."]},
            {"question": "What does the writer often do after class?", "answer": f"They often {activity} on the playground.", "explanation": "The last sentence gives the activity.", "options": None},
        ]
        genre = "说明文"
    elif kind == 5:
        title = "A Busy Weekend"
        body = (
            f"{name} is busy this weekend. On Saturday morning, {name} cleans the room and helps mother cook {food}. "
            f"In the afternoon, {name} goes to the {place} with {name2}. "
            f"On Sunday, {name} does homework and reads books at home."
        )
        questions = [
            {"question": "What does the writer do on Saturday morning?", "answer": "Cleans the room and helps mother cook.", "explanation": "The second sentence lists Saturday morning activities.", "options": None},
            {"question": "Who does the writer go to the place with?", "answer": name2, "explanation": "The third sentence names the friend.", "options": [f"A. {name2}.", f"B. {rng.choice(_EN_NAMES)}.", f"C. {rng.choice(_EN_NAMES)}."]},
            {"question": "What does the writer do on Sunday?", "answer": "Does homework and reads books at home.", "explanation": "The last sentence lists Sunday activities.", "options": None},
        ]
        genre = "记叙文"
    elif kind == 6:
        title = "My Favourite Season"
        season = rng.choice(["spring", "summer", "autumn", "winter"])
        weather = {"spring": "warm", "summer": "hot", "autumn": "cool", "winter": "cold"}[season]
        body = (
            f"My favourite season is {season}. The weather is {weather} in {season}. "
            f"I like to wear {colour} clothes in {season}. "
            f"I often {activity} with my friends. I think {season} is a nice season."
        )
        questions = [
            {"question": "What is the writer's favourite season?", "answer": f"{season.capitalize()}.", "explanation": "The first sentence names the season.", "options": [f"A. {season.capitalize()}.", "B. Spring.", "C. Winter."] if season not in ("spring", "winter") else None},
            {"question": f"What is the weather like in {season}?", "answer": f"It is {weather}.", "explanation": "The second sentence describes the weather.", "options": None},
            {"question": "What does the writer often do with friends?", "answer": f"They often {activity}.", "explanation": "The fourth sentence gives the activity.", "options": None},
        ]
        genre = "写景"
    elif kind == 7:
        title = f"My Friend {name}"
        body = (
            f"{name} is my good friend. She is {age} years old. She has {colour} hair and big eyes. "
            f"She likes {subject} very much. We often {activity} together after school. "
            f"I am happy to have such a good friend."
        )
        questions = [
            {"question": f"What does {name} look like?", "answer": f"She has {colour} hair and big eyes.", "explanation": "The third sentence describes her appearance.", "options": None},
            {"question": f"What does {name} like very much?", "answer": f"{subject}.", "explanation": "The fourth sentence gives her favourite subject.", "options": [f"A. {subject}.", f"B. {rng.choice(_EN_SUBJECTS)}.", f"C. {rng.choice(_EN_SUBJECTS)}."]},
            {"question": "What do they often do together after school?", "answer": f"They often {activity}.", "explanation": "The fifth sentence gives the activity.", "options": None},
        ]
        genre = "写人"
    elif kind == 8:
        title = "My Room"
        body = (
            f"This is {name}'s room. It is not big but very clean. "
            f"There is a bed, a desk and a chair in the room. The bed is {colour}. "
            f"On the desk, there are some books and a pencil box. {name} likes the room very much."
        )
        questions = [
            {"question": "What is in the room?", "answer": "A bed, a desk and a chair.", "explanation": "The third sentence lists the furniture.", "options": None},
            {"question": "What colour is the bed?", "answer": f"It is {colour}.", "explanation": "The fourth sentence gives the colour.", "options": None},
            {"question": "What is on the desk?", "answer": "Some books and a pencil box.", "explanation": "The fifth sentence lists the things on the desk.", "options": ["A. Some books and a pencil box.", "B. A bed and a chair.", "C. Some clothes and a bag."]},
        ]
        genre = "写物"
    else:
        title = f"A Trip to the {place.capitalize()}"
        transport = rng.choice(["bus", "car", "bike", "train"])
        body = (
            f"On Sunday morning, {name} went to the {place} with her parents. They went there by {transport}. "
            f"At the {place}, they saw many interesting things. They took many photos and {activity}. "
            f"They went home at five in the afternoon."
        )
        questions = [
            {"question": f"How did they go to the {place}?", "answer": f"By {transport}.", "explanation": "The second sentence says how they went there.", "options": [f"A. By {transport}.", "B. On foot.", "C. By plane."]},
            {"question": "What did they do there?", "answer": f"They took many photos and {activity}.", "explanation": "The fourth sentence lists their activities.", "options": None},
            {"question": "When did they go home?", "answer": "At five in the afternoon.", "explanation": "The last sentence gives the time.", "options": None},
        ]
        genre = "记叙文"

    return {
        "title": title,
        "genre": genre,
        "body": body,
        "questions": questions,
    }


# ---------------------------------------------------------------------------
# Chinese writing prompts
# ---------------------------------------------------------------------------

_CHINESE_WRITING_TEMPLATES = [
    ("看图写话", "快乐的节日", "看图或回忆生活，写一写你最喜欢的节日，写清楚时间、人物和活动，不少于3句话。", "节日、热闹、礼物、笑脸", "我最喜欢的节日是……；这一天……"),
    ("写话", "我家的小院", "按一定顺序观察小院，写一写院子里的景物和家人的活动，不少于3句话。", "院子、花草、果树、笑声", "我家的小院里有……；每到傍晚……"),
    ("记叙文", "一次难忘的旅行", "写一次旅行经历，按顺序写清时间、地点、人物和经过，表达自己的感受。", "出发、风景、同伴、难忘", "去年暑假，我和……"),
    ("写景", "美丽的校园", "按游览顺序介绍校园，抓住一两处景物写具体，表达对校园的喜爱。", "操场、花坛、教学楼、四季", "走进校园，首先看到……"),
    ("记叙文", "我的小制作", "写一次手工制作的经过，用上表示顺序的词语，写清步骤和心情。", "准备、先、接着、最后", "今天，我准备做……；首先……"),
    ("记叙文", "雨中的伞", "写一件下雨天发生的事，注意写清人物的动作和语言，表达真情实感。", "乌云、雨点、雨伞、感动", "放学时，天空突然……"),
    ("想象", "假如我会飞", "展开想象，写一写如果你会飞，想去哪里、做什么，语句通顺，不少于300字。", "翅膀、天空、白云、梦想", "假如我会飞，我要……"),
    ("记叙文", "我最喜欢的书", "介绍一本你最喜欢的书，写清书名、主要内容以及喜欢它的理由。", "书名、人物、故事、收获", "我最喜欢的一本书是……"),
    ("书信", "给老师的一封信", "用书信的格式给老师写一封信，说说你的近况和心里话，注意称呼和祝福语。", "敬爱的、感谢、成长、祝福", "敬爱的老师：您好！……"),
    ("读后感想", "读《成长的故事》有感", "读懂一篇关于成长的文章，联系自己的生活写一写感受，不少于400字。", "成长、坚持、感动、启示", "读完这篇文章，我明白了……"),
    ("记叙文", "那一次，我真勇敢", "写一件自己克服困难、勇敢面对的事情，写清心理变化和结果。", "紧张、鼓励、尝试、成功", "每当想起那件事，我就……"),
    ("写人", "我身边的榜样", "选择身边一个人，通过具体事例写出他（她）值得学习的地方。", "认真、热心、坚持、榜样", "在我身边，有一个人……"),
]


def chinese_writing_supplement(slot: int, grade: int, semester: str) -> tuple[str, str, str, str, str]:
    """Return (genre, title, requirements, ref_words, ref_patterns)."""
    base = list(_CHINESE_WRITING_TEMPLATES[slot % len(_CHINESE_WRITING_TEMPLATES)])
    if slot >= len(_CHINESE_WRITING_TEMPLATES):
        base[1] = f"{base[1]}（{slot + 1}）"
    if grade <= 2:
        base[0] = "看图写话" if base[0] not in ("写话", "看图写话") else base[0]
        base[2] = f"{base[2]}（用一两句话写清楚即可）"
    return (base[0], base[1], base[2], base[3], base[4])


# ---------------------------------------------------------------------------
# English writing tasks
# ---------------------------------------------------------------------------

_EN_WRITING_TEMPLATES = [
    ("记叙文", "My Mother", "介绍你的妈妈，写一写她的外貌、性格和她为你做的事情。", "kind, cook, help, love", "My mother is... / She likes... / I love her because..."),
    ("写人", "My Teacher", "介绍你最喜欢的一位老师，写一写他（她）的样子和上课的特点。", "tall, friendly, teach, interesting", "My favourite teacher is... / He/She is..."),
    ("写物", "My Favourite Animal", "介绍你最喜欢的动物，写清它的样子、习性和你喜欢它的原因。", "cute, eat, play, live", "My favourite animal is... / It is... / It likes..."),
    ("写景", "My Hometown", "介绍你的家乡，写一写那里的气候、景物和人们的生活。", "beautiful, river, friendly, love", "My hometown is... / There is... / People here are..."),
    ("记叙文", "A Trip to the Park", "写一次去公园的经历，交代时间、天气、人物和活动。", "sunny, park, fly a kite, happy", "Last Sunday, I went to... / We..."),
    ("记叙文", "My Birthday", "介绍你的一次生日，写清时间、收到的礼物和当时的心情。", "birthday, present, cake, excited", "My birthday is on... / I got..."),
    ("写人", "A Good Friend", "介绍你的好朋友，写一写他（她）的外貌、爱好和你们一起做的事。", "friendly, hobby, help, together", "My good friend is... / We often..."),
    ("写物", "My Favourite Book", "介绍你最喜欢的一本书，写清书名、主要内容和喜欢的原因。", "story, character, interesting, learn", "My favourite book is... / It is about..."),
    ("记叙文", "My School Life", "介绍你的校园生活，写一写学校环境、课程和课外活动。", "classroom, subject, playground, after class", "My school is... / I like..."),
    ("记叙文", "A Special Day", "写特别的一天，按时间顺序记录发生的事情和你的感受。", "morning, afternoon, surprise, remember", "It was a special day. In the morning..."),
    ("写事", "My Hobbies", "介绍你的爱好，写清你喜欢做什么、多久做一次以及收获。", "hobby, like, often, happy", "I have many hobbies. I like..."),
    ("应用文", "How to Be a Good Student", "写几条做一名好学生的建议，用上 should / shouldn't，不少于5句话。", "listen, homework, help, polite", "A good student should... / We shouldn't..."),
]


def english_writing_supplement(slot: int, grade: int, semester: str) -> dict:
    genre, title, requirements, words, patterns = _EN_WRITING_TEMPLATES[slot % len(_EN_WRITING_TEMPLATES)]
    if slot >= len(_EN_WRITING_TEMPLATES):
        title = f"{title} ({slot + 1})"
    min_sentences = 4 if grade <= 2 else (6 if grade <= 4 else 8)
    writing_lines = 6 if grade <= 2 else (8 if grade <= 4 else 10)
    return {
        "genre": genre,
        "title": title,
        "requirements": f"{requirements} 不少于 {min_sentences} 句话。",
        "writing_lines": writing_lines,
        "outline_tips": f"参考词汇：{words}；参考句型：{patterns}",
        "picture_prompt": f"参考词汇：{words}",
    }


# ---------------------------------------------------------------------------
# English grammar / sentence-pattern exercises
# ---------------------------------------------------------------------------

CORE_EXERCISE_TYPES = ["单项选择", "选词填空", "连词成句", "翻译"]


def _exercise_pools(key: str) -> dict:
    data = english_data.ENGLISH[key]
    words = [(str(item["word"]), str(item["meaning"]), item.get("phonetic")) for item in data["words"]]
    phrases = [(str(pair[0]), str(pair[1])) for pair in data["phrases"]]
    sentences = [(str(pair[0]), str(pair[1])) for pair in data["sentences"]]
    return {"words": words, "phrases": phrases, "sentences": sentences}


def _shuffled_choices(correct: str, distractors: list[str], rng: random.Random) -> tuple[list[str], str, str]:
    choices = [correct]
    for item in distractors:
        if item and item != correct and item not in choices:
            choices.append(item)
        if len(choices) == 4:
            break
    while len(choices) < 4:
        choices.append(f"选项{len(choices) + 1}")
    rng.shuffle(choices)
    letter = "ABCD"[choices.index(correct)]
    formatted = "  ".join(f"{'ABCD'[index]}. {choice}" for index, choice in enumerate(choices))
    return choices, f"{letter}. {correct}", formatted


def _tokens_permutations(tokens: list[str], original: str) -> list[str]:
    """Return deterministic non-original token orders for a sentence."""
    perms: list[str] = []
    count = len(tokens)
    if count <= 1:
        return perms
    seen = {original}
    for shift in range(1, count):
        rotated = tokens[shift:] + tokens[:shift]
        candidate = " / ".join(rotated)
        if candidate not in seen:
            seen.add(candidate)
            perms.append(candidate)
    reversed_tokens = list(reversed(tokens))
    candidate = " / ".join(reversed_tokens)
    if candidate not in seen:
        seen.add(candidate)
        perms.append(candidate)
    # Deterministic rotation-based fallback for very short sentences.
    for index in range(2, max(3, count * 4)):
        rotated = tokens[index % count:] + tokens[: index % count]
        candidate = " / ".join(rotated)
        if candidate not in seen:
            seen.add(candidate)
            perms.append(candidate)
        if len(perms) >= 9:
            break
    return perms


def english_exercise_supplement(key: str, exercise_type: str, unit_index: int, seq: int) -> dict:
    """Generate one deterministic original exercise of ``exercise_type``.

    Prompts are constructed so that ten consecutive ``seq`` values for the same
    grade/semester, unit and type always yield ten distinct questions.
    """
    pools = _exercise_pools(key)
    words = pools["words"]
    phrases = pools["phrases"]
    sentences = pools["sentences"]
    rng = random.Random(f"en-ex|{key}|{exercise_type}|{unit_index}|{seq}")

    if exercise_type == "单项选择":
        forms: list[tuple[str, str, str]] = [("word", word, meaning) for word, meaning, _p in words]
        forms += [("phrase", phrase, meaning) for phrase, meaning in phrases]
        idx = (seq + unit_index * 5) % len(forms)
        direction = (idx + unit_index + seq) % 2
        kind, target, meaning = forms[idx]
        if kind == "word":
            if direction == 0:
                other_values = [w for w, _m, _p in words if w != target]
                choices, answer, formatted = _shuffled_choices(target, rng.sample(other_values, min(3, len(other_values))), rng)
                prompt = f"“{meaning}”用英语怎么说？ {formatted}"
                explanation = f"“{meaning}”对应的英文单词是 {target}。"
            else:
                other_values = [m for _w, m, _p in words if m != meaning]
                choices, answer, formatted = _shuffled_choices(meaning, rng.sample(other_values, min(3, len(other_values))), rng)
                prompt = f"单词 {target} 的中文意思是？ {formatted}"
                explanation = f"{target} 的意思是“{meaning}”。"
        else:
            if direction == 0:
                other_values = [p for p, _m in phrases if p != target]
                choices, answer, formatted = _shuffled_choices(target, rng.sample(other_values, min(3, len(other_values))), rng)
                prompt = f"“{meaning}”用英语怎么说？ {formatted}"
                explanation = f"“{meaning}”对应的英文短语是 {target}。"
            else:
                other_values = [m for _p, m in phrases if m != meaning]
                choices, answer, formatted = _shuffled_choices(meaning, rng.sample(other_values, min(3, len(other_values))), rng)
                prompt = f"短语 {target} 的中文意思是？ {formatted}"
                explanation = f"{target} 的意思是“{meaning}”。"
        return {
            "type": exercise_type,
            "prompt": prompt,
            "answer": answer,
            "explanation": explanation,
            "difficulty": "基础",
        }

    if exercise_type == "选词填空":
        # word -> missing letters / bracket choice, phrase -> blanked phrase
        forms_w: list[tuple[str, str, str, str]] = []
        for word, meaning, _phonetic in words:
            forms_w.append(("blank_letters", word, meaning, ""))
            forms_w.append(("bracket", word, meaning, ""))
        for phrase, meaning in phrases:
            forms_w.append(("phrase_blank", phrase, meaning, ""))
        idx = (seq + unit_index * 3) % len(forms_w)
        kind, target, meaning, _extra = forms_w[idx]
        if kind == "blank_letters":
            hidden = target[0] + " _ " * (len(target) - 1) if len(target) > 1 else target
            prompt = f"选词填空：根据中文“{meaning}”补全单词 {hidden.strip()}"
            answer = target
        elif kind == "bracket":
            other_choices = [w for w, _m, _p in words if w != target]
            other = rng.choice(other_choices) if other_choices else "word"
            prompt = f"选词填空：选择括号中正确的单词：{meaning} —— ______ （{target} / {other}）"
            answer = target
        else:
            tokens_in_phrase = target.split()
            target_index = (unit_index + seq) % len(tokens_in_phrase) if tokens_in_phrase else 0
            blanked_word = tokens_in_phrase[target_index] if tokens_in_phrase else target
            blanked_tokens = list(tokens_in_phrase)
            if blanked_tokens:
                blanked_tokens[target_index] = "______"
            blanked = " ".join(blanked_tokens) if blanked_tokens else target
            prompt = f"选词填空：根据中文“{meaning}”补全英文短语：{blanked}"
            answer = blanked_word
        return {
            "type": exercise_type,
            "prompt": prompt,
            "answer": answer,
            "explanation": f"“{meaning}”的英文是 {target}。",
            "difficulty": "基础",
        }

    if exercise_type == "连词成句":
        sentence_index = seq % len(sentences)
        occurrence = seq // len(sentences)
        sentence, meaning = sentences[sentence_index]
        tokens = sentence.split()
        original = " / ".join(tokens)
        perms = _tokens_permutations(tokens, original)
        if not perms:
            # Degenerate one-token sentence: fall back to the next sentence.
            sentence, meaning = sentences[(sentence_index + 1) % len(sentences)]
            tokens = sentence.split()
            original = " / ".join(tokens)
            perms = _tokens_permutations(tokens, original) or [original, " ".join(reversed(tokens))]
        order = perms[(occurrence + unit_index) % len(perms)]
        prompt = "连词成句：" + order
        return {
            "type": exercise_type,
            "prompt": prompt,
            "answer": sentence,
            "explanation": f"连成完整的句子：{sentence}（{meaning}）。",
            "difficulty": "基础",
        }

    if exercise_type == "翻译":
        forms_t: list[tuple[str, str, str]] = []
        for sentence, meaning in sentences:
            forms_t.append((sentence, meaning, "en"))
            forms_t.append((meaning, sentence, "zh"))
        for phrase, meaning in phrases:
            forms_t.append((phrase, meaning, "en"))
            forms_t.append((meaning, phrase, "zh"))
        for word, meaning, _phonetic in words:
            forms_t.append((word, meaning, "en"))
            forms_t.append((meaning, word, "zh"))
        idx = (seq * 3 + unit_index * 7) % len(forms_t)
        source_text, answer_text, direction = forms_t[idx]
        stems_zh = ["翻译成中文：", "请写出中文意思：", "把下面的内容翻译成中文："]
        stems_en = ["翻译成英文：", "请用英语表达：", "把下面的中文翻译成英文："]
        if direction == "en":
            prompt = f"{stems_zh[idx % len(stems_zh)]}{source_text}"
        else:
            prompt = f"{stems_en[idx % len(stems_en)]}{source_text}"
        return {
            "type": exercise_type,
            "prompt": prompt,
            "answer": answer_text,
            "explanation": f"{source_text} 的意思是“{answer_text}”。",
            "difficulty": "基础",
        }

    # 单词拼写 or any extra legacy type
    forms_s: list[tuple[str, str, str, str]] = []
    for word, meaning, phonetic in words:
        if phonetic:
            forms_s.append(("phonetic", word, meaning, phonetic))
        forms_s.append(("blank_letters", word, meaning, ""))
        forms_s.append(("meaning", word, meaning, ""))
        forms_s.append(("scramble", word, meaning, ""))
    idx = (seq + unit_index * 5) % len(forms_s)
    kind, word, meaning, phonetic = forms_s[idx]
    stems = ["根据中文意思写出单词：", "请写出对应的英文单词：", "看中文写单词："]
    stem = stems[idx % len(stems)]
    if kind == "phonetic":
        prompt = f"根据音标 {phonetic} 和中文“{meaning}”写出单词。"
    elif kind == "blank_letters":
        hidden = word[0] + " _ " * (len(word) - 1) if len(word) > 1 else word
        prompt = f"{stem}根据中文“{meaning}”补全单词：{hidden.strip()}"
    elif kind == "meaning":
        prompt = f"{stem}{meaning}"
    else:
        letters = list(word)
        rng.shuffle(letters)
        if "".join(letters) == word and len(letters) > 1:
            letters.reverse()
        prompt = f"把打乱的字母重新排成单词：{' '.join(letters)}（提示：{meaning}）"
    return {
        "type": exercise_type,
        "prompt": prompt,
        "answer": word,
        "explanation": f"“{meaning}”的英文单词是 {word}。",
        "difficulty": "基础",
    }
