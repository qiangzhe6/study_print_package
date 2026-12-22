"""Original primary-school English learning content for grades 1-6 (12 semesters).

Every item in this module was written for this project.  It is labelled
``原创生成`` by the curriculum importer and must never be presented as an
official textbook text.  The topic sequence follows the general primary
English curriculum themes (self, family, school, nature, world), while all
wording, examples and exercises are original.
"""

from __future__ import annotations


def _w(word, phonetic, pos, meaning, example, plural=None, past=None):
    return {
        "word": word,
        "phonetic": phonetic,
        "part_of_speech": pos,
        "meaning": meaning,
        "example": example,
        "plural": plural,
        "past": past,
    }


def _x(kind, prompt, answer, explanation, difficulty="基础"):
    return {
        "type": kind,
        "prompt": prompt,
        "answer": answer,
        "explanation": explanation,
        "difficulty": difficulty,
    }


def _r(title, genre, body, questions):
    return {
        "title": title,
        "genre": genre,
        "body": body,
        "questions": [
            {"question": q, "answer": a, "explanation": e, "options": options}
            for q, a, e, options in questions
        ],
    }


def _t(genre, title, requirements, lines, outline_tips, picture_prompt=None):
    return {
        "genre": genre,
        "title": title,
        "requirements": requirements,
        "writing_lines": lines,
        "outline_tips": outline_tips,
        "picture_prompt": picture_prompt,
    }


ENGLISH: dict[str, dict] = {
    "1A": {
        "theme": "问候与学习用品",
        "words": [
            _w("hello", "həˈləʊ", "int.", "你好", "Hello! I am Amy."),
            _w("name", "neɪm", "n.", "名字", "My name is Tom.", plural="names"),
            _w("book", "bʊk", "n.", "书", "This is my book.", plural="books"),
            _w("pen", "pen", "n.", "钢笔", "I have a pen.", plural="pens"),
            _w("red", "red", "adj.", "红色的", "The apple is red."),
            _w("blue", "bluː", "adj.", "蓝色的", "The sky is blue."),
            _w("one", "wʌn", "num.", "一", "I have one ruler."),
            _w("two", "tuː", "num.", "二", "Two books are on the desk."),
        ],
        "phrases": [
            ("good morning", "早上好"),
            ("stand up", "起立"),
            ("sit down", "坐下"),
            ("thank you", "谢谢你"),
        ],
        "sentences": [
            ("Hello! I'm Lingling.", "你好！我是玲玲。"),
            ("What's your name?", "你叫什么名字？"),
            ("Nice to meet you.", "很高兴见到你。"),
            ("This is my pen.", "这是我的钢笔。"),
        ],
        "exercises": [
            _x("单项选择", "— Hello! — ______!", "B. Hello", "别人说 Hello 时，也用 Hello 回应。"),
            _x("单项选择", "This is ______ book.", "A. my", "my 表示“我的”，放在名词前。"),
            _x("选词填空", "I have two ______ (pen).", "pens", "two 后接可数名词复数，pen 变 pens。"),
            _x("连词成句", "is / this / my / ruler", "This is my ruler.", "This is... 是介绍事物的常用句型。"),
            _x("单词拼写", "b__k（书）", "book", "书：book。"),
            _x("翻译", "Good morning!", "早上好！", "Good morning 是早晨问候语。"),
        ],
        "reading": _r(
            "My Schoolbag",
            "记叙文",
            "Hello! I am Lily. Look at my schoolbag. It is red and blue. A book, a pen and two rulers are in it. I like my schoolbag.",
            [
                ("What colour is Lily's schoolbag?", "It is red and blue.", "短文第二句直接写明 schoolbag is red and blue。", None),
                ("How many rulers are in the schoolbag?", "Two.", "文中说 two rulers are in it。", ["A. One.", "B. Two.", "C. Three."]),
                ("What is in the schoolbag?", "A book, a pen and two rulers.", "短文第三句列出了书包里的物品。", None),
            ],
        ),
        "writing": [
            _t("字母与单词书写", "Letters and Words A–H", "按正确笔顺在四线三格中书写字母 Aa–Hh，并抄写 book、pen、red、blue 各两遍。", 6, "注意字母占格：大写字母占上两格，小写字母按字母形态占相应格子。", "四线三格示例：Aa Bb Cc Dd Ee Ff Gg Hh"),
            _t("看图写句子", "This is my pen", "看学习用品图片，用“This is my...”写两句话。", 4, "先写出物品名称，注意句首大写和句末标点。", "图片中有 a pen, a book, a ruler"),
        ],
    },
    "1B": {
        "theme": "家庭、动物与食物",
        "words": [
            _w("father", "ˈfɑːðə", "n.", "父亲", "This is my father.", plural="fathers"),
            _w("mother", "ˈmʌðə", "n.", "母亲", "My mother is kind.", plural="mothers"),
            _w("sister", "ˈsɪstə", "n.", "姐妹", "She is my sister.", plural="sisters"),
            _w("brother", "ˈbrʌðə", "n.", "兄弟", "He is my brother.", plural="brothers"),
            _w("cat", "kæt", "n.", "猫", "The cat is black.", plural="cats"),
            _w("dog", "dɒɡ", "n.", "狗", "I have a dog.", plural="dogs"),
            _w("apple", "ˈæpl", "n.", "苹果", "I like apples.", plural="apples"),
            _w("milk", "mɪlk", "n.", "牛奶", "I drink milk every day."),
        ],
        "phrases": [
            ("my family", "我的家庭"),
            ("in the box", "在盒子里"),
            ("some milk", "一些牛奶"),
            ("look at", "看……"),
        ],
        "sentences": [
            ("This is my father.", "这是我的父亲。"),
            ("I like apples.", "我喜欢苹果。"),
            ("The cat is under the chair.", "猫在椅子下面。"),
            ("Look at the bird.", "看那只鸟。"),
        ],
        "exercises": [
            _x("单项选择", "I like ______.", "B. apples", "like 后接可数名词复数表示喜欢一类事物。"),
            _x("单项选择", "The cat is ______ the chair.", "A. under", "under 表示“在……下面”。"),
            _x("选词填空", "This is my ______ (brother / brothers).", "brother", "介绍一个人用单数 brother。"),
            _x("连词成句", "is / this / my / family", "This is my family.", "介绍家庭用 This is my family."),
            _x("翻译", "I have a dog.", "我有一只狗。", "have 表示“有”。"),
            _x("单词拼写", "m__lk（牛奶）", "milk", "牛奶：milk。"),
        ],
        "reading": _r(
            "My Family",
            "记叙文",
            "This is my family. My father is tall. My mother is kind. I have a brother. We have a cat. Its name is Mimi. We all like Mimi.",
            [
                ("Who is tall in the family?", "My father.", "第二句 My father is tall 直接回答。", None),
                ("What is the cat's name?", "Mimi.", "文中说 Its name is Mimi.", ["A. Lily.", "B. Mimi.", "C. Coco."]),
                ("Do they like the cat?", "Yes, they do.", "最后一句 We all like Mimi 表明大家都喜欢它。", None),
            ],
        ),
        "writing": [
            _t("单词书写", "Copy the Words", "在四线三格中抄写 father、mother、cat、apple，每个两遍。", 6, "注意字母间距均匀，单词之间留出适当空隙。", "抄写内容：father mother cat apple"),
            _t("看图写句子", "My Family", "看家庭图片，用“This is my...”写两句话介绍家人。", 4, "先写人物，再写一句简单的描述，如 He is tall.", "图片中有 father, mother, brother"),
        ],
    },
    "2A": {
        "theme": "朋友与学校生活",
        "words": [
            _w("friend", "frend", "n.", "朋友", "She is my friend.", plural="friends"),
            _w("teacher", "ˈtiːtʃə", "n.", "老师", "Miss Li is my teacher.", plural="teachers"),
            _w("student", "ˈstjuːdnt", "n.", "学生", "I am a student.", plural="students"),
            _w("tall", "tɔːl", "adj.", "高的", "My brother is tall."),
            _w("short", "ʃɔːt", "adj.", "矮的；短的", "The girl is short."),
            _w("happy", "ˈhæpi", "adj.", "快乐的", "We are happy at school."),
            _w("rice", "raɪs", "n.", "米饭", "I eat rice for lunch."),
            _w("fish", "fɪʃ", "n.", "鱼", "The fish is in the water.", plural="fish"),
        ],
        "phrases": [
            ("play football", "踢足球"),
            ("read a book", "读书"),
            ("in the morning", "在上午"),
            ("go to school", "去上学"),
        ],
        "sentences": [
            ("She is my friend.", "她是我的朋友。"),
            ("He is tall.", "他很高。"),
            ("I like fish.", "我喜欢鱼。"),
            ("Let's read a book.", "我们一起读书吧。"),
        ],
        "exercises": [
            _x("单项选择", "She ______ my friend.", "A. is", "主语 She 是第三人称单数，be 动词用 is。"),
            _x("单项选择", "My father is very ______.", "B. tall", "tall 形容人个子高。"),
            _x("选词填空", "I like ______ (fish / fishs).", "fish", "fish 表示“鱼肉”时不可数，表示“鱼”时单复数同形。"),
            _x("连词成句", "is / my / she / friend", "She is my friend.", "主系表结构：She is my friend."),
            _x("翻译", "Let's read a book.", "我们一起读书吧。", "Let's 后接动词原形。"),
            _x("单项选择", "We are ______ at school.", "C. happy", "happy 表示“快乐的”，符合语境。"),
        ],
        "reading": _r(
            "My Best Friend",
            "记叙文",
            "I have a best friend. Her name is Lucy. She is nine. She is tall and kind. We go to school together. We like reading books. We are happy every day.",
            [
                ("How old is Lucy?", "She is nine.", "文中 She is nine 直接给出年龄。", None),
                ("What do they like doing?", "They like reading books.", "文中说 We like reading books.", ["A. Playing football.", "B. Reading books.", "C. Swimming."]),
                ("Is Lucy kind?", "Yes, she is.", "文中 She is tall and kind 说明她很友善。", None),
            ],
        ),
        "writing": [
            _t("写人", "My Friend", "写一写你的好朋友，介绍他（她）的名字、年龄和特点，不少于 5 句话。", 8, "可以从姓名、年龄、外貌、性格和共同爱好几个方面来写。", "参考句型：My friend is... / He is... / We like..."),
            _t("看图写话", "A Happy Day", "看同学们在操场活动的图片，写 4—6 句话，写清人物、地点和活动。", 8, "开头交代时间和地点，中间写活动，结尾写心情。", "图片：同学们在操场上踢足球、读书"),
        ],
    },
    "2B": {
        "theme": "食物、天气与衣物",
        "words": [
            _w("water", "ˈwɔːtə", "n.", "水", "Please drink some water."),
            _w("bread", "bred", "n.", "面包", "I have bread for breakfast."),
            _w("cake", "keɪk", "n.", "蛋糕", "The cake is sweet.", plural="cakes"),
            _w("sunny", "ˈsʌni", "adj.", "晴朗的", "It is sunny today."),
            _w("rainy", "ˈreɪni", "adj.", "下雨的", "It is rainy in spring."),
            _w("coat", "kəʊt", "n.", "外套", "Put on your coat.", plural="coats"),
            _w("shoes", "ʃuːz", "n.", "鞋", "These shoes are new."),
            _w("breakfast", "ˈbrekfəst", "n.", "早餐", "I have breakfast at seven."),
        ],
        "phrases": [
            ("a glass of water", "一杯水"),
            ("have breakfast", "吃早餐"),
            ("put on", "穿上"),
            ("go home", "回家"),
        ],
        "sentences": [
            ("I'd like some bread.", "我想要一些面包。"),
            ("It is sunny today.", "今天天气晴朗。"),
            ("Put on your coat.", "穿上你的外套。"),
            ("We go home at four.", "我们四点回家。"),
        ],
        "exercises": [
            _x("单项选择", "It is ______ today. Take an umbrella.", "B. rainy", "下雨天需要带伞，rainy 表示“下雨的”。"),
            _x("单项选择", "I'd like ______ water.", "A. some", "water 是不可数名词，用 some 修饰。"),
            _x("选词填空", "______ on your coat. (Put / Take)", "Put", "put on 表示“穿上”。"),
            _x("连词成句", "is / sunny / it / today", "It is sunny today.", "描述天气用 It is + 天气形容词。"),
            _x("翻译", "We go home at four.", "我们四点回家。", "at four 表示“在四点”。"),
            _x("单项选择", "I have ______ at seven.", "C. breakfast", "have breakfast 表示“吃早餐”。"),
        ],
        "reading": _r(
            "A Rainy Day",
            "记叙文",
            "It is rainy today. I put on my coat and shoes. I go to school with my sister. We have bread and milk for breakfast. After school, we go home at four. I like rainy days.",
            [
                ("What is the weather like today?", "It is rainy.", "短文第一句直接交代天气。", None),
                ("What do they have for breakfast?", "Bread and milk.", "文中说 We have bread and milk for breakfast.", ["A. Rice and fish.", "B. Bread and milk.", "C. Cake and water."]),
                ("When do they go home?", "At four.", "最后第二句 We go home at four 给出时间。", None),
            ],
        ),
        "writing": [
            _t("写话", "My Favourite Food", "介绍你最喜欢的食物，写清它是什么、味道如何、你什么时候吃，不少于 5 句话。", 8, "可使用 I like... / It is... / I eat it... 等句型。", "参考词汇：rice, bread, cake, fish, milk"),
            _t("看图写话", "A Rainy Day", "观察下雨的图片，写 4—6 句话，写出天气、衣物和活动。", 8, "先写天气，再写穿什么、去哪里、做什么。", "图片：下雨天，孩子穿着雨衣和雨鞋去上学"),
        ],
    },
    "3A": {
        "theme": "学习用品与健康生活",
        "words": [
            _w("schoolbag", "ˈskuːlbæɡ", "n.", "书包", "My schoolbag is heavy.", plural="schoolbags"),
            _w("ruler", "ˈruːlə", "n.", "尺子", "Where is my ruler?", plural="rulers"),
            _w("eraser", "ɪˈreɪzə", "n.", "橡皮", "May I use your eraser?", plural="erasers"),
            _w("crayon", "ˈkreɪən", "n.", "蜡笔", "I have a red crayon.", plural="crayons"),
            _w("mouth", "maʊθ", "n.", "嘴", "Open your mouth, please.", plural="mouths"),
            _w("hand", "hænd", "n.", "手", "Wash your hands before lunch.", plural="hands"),
            _w("healthy", "ˈhelθi", "adj.", "健康的", "Vegetables are healthy."),
            _w("favourite", "ˈfeɪvərɪt", "adj.", "最喜欢的", "Blue is my favourite colour."),
        ],
        "phrases": [
            ("in the classroom", "在教室里"),
            ("have breakfast", "吃早餐"),
            ("go to school", "去上学"),
            ("a piece of bread", "一片面包"),
        ],
        "sentences": [
            ("Where is my ruler?", "我的尺子在哪里？"),
            ("It's in your schoolbag.", "它在你的书包里。"),
            ("Touch your head.", "摸摸你的头。"),
            ("My favourite colour is blue.", "我最喜欢的颜色是蓝色。"),
        ],
        "exercises": [
            _x("单项选择", "— Where is my eraser? — ______ in your pencil box.", "B. It's", "eraser 是单数，用 It is / It's 回答位置。"),
            _x("单项选择", "My favourite colour ______ blue.", "A. is", "主语 colour 是单数，be 动词用 is。"),
            _x("选词填空", "Wash your ______ (hand / hands) before lunch.", "hands", "两只手用复数 hands。"),
            _x("连词成句", "is / where / my / ruler", "Where is my ruler?", "特殊疑问句 Where is...? 询问位置。"),
            _x("翻译", "Touch your head.", "摸摸你的头。", "Touch 表示“触摸”。"),
            _x("单项选择", "Vegetables are ______.", "C. healthy", "healthy 表示“健康的”。"),
        ],
        "reading": _r(
            "Our Playground",
            "说明文",
            "Our school has a big playground. In the morning, we do morning exercises there. At break time, some students run and jump. Some play football. We all like our playground.",
            [
                ("Where do the students do morning exercises?", "On the big playground.", "短文第二句说在操场上做早操。", None),
                ("What do some students do at break time?", "Some run and jump, and some play football.", "短文第三、四句写了课间活动。", ["A. Read books.", "B. Run, jump and play football.", "C. Go to the library."]),
                ("Do the students like the playground?", "Yes, they do.", "最后一句 We all like our playground 表明喜欢。", None),
            ],
        ),
        "writing": [
            _t("状物", "My Schoolbag", "介绍你的书包，写一写它的颜色、里面有什么以及你对它的感情，不少于 6 句话。", 8, "按“总—分—总”的顺序：先介绍书包，再写物品，最后写感受。", "参考句型：My schoolbag is... / There is... / I like it."),
            _t("写话", "My Favourite Colour", "介绍你最喜欢的颜色，写出它能让你想到什么、你在哪里能看到它，不少于 5 句话。", 8, "可以写一种或两种事物，用 because 说明原因。", "参考词汇：red, blue, green, apple, sky, grass"),
        ],
    },
    "3B": {
        "theme": "动物、水果与位置",
        "words": [
            _w("elephant", "ˈelɪfənt", "n.", "大象", "The elephant has a long nose.", plural="elephants"),
            _w("giraffe", "dʒəˈrɑːf", "n.", "长颈鹿", "The giraffe is very tall.", plural="giraffes"),
            _w("lion", "ˈlaɪən", "n.", "狮子", "The lion is strong.", plural="lions"),
            _w("monkey", "ˈmʌŋki", "n.", "猴子", "The monkey likes bananas.", plural="monkeys"),
            _w("strawberry", "ˈstrɔːbəri", "n.", "草莓", "I like strawberries.", plural="strawberries"),
            _w("watermelon", "ˈwɔːtəmelən", "n.", "西瓜", "The watermelon is sweet.", plural="watermelons"),
            _w("orange", "ˈɒrɪndʒ", "n.", "橙子；橙色", "This orange is juicy.", plural="oranges"),
            _w("grape", "ɡreɪp", "n.", "葡萄", "The grapes are purple.", plural="grapes"),
        ],
        "phrases": [
            ("in the zoo", "在动物园里"),
            ("look at", "看……"),
            ("how many", "多少"),
            ("a lot of", "许多"),
        ],
        "sentences": [
            ("Look at the elephant. It has a long nose.", "看那头大象。它有一个长鼻子。"),
            ("How many apples do you see? I see twelve.", "你看到多少个苹果？我看到十二个。"),
            ("I like strawberries.", "我喜欢草莓。"),
            ("The monkey is climbing a tree.", "猴子正在爬树。"),
        ],
        "exercises": [
            _x("单项选择", "The elephant ______ a long nose.", "B. has", "主语 The elephant 是第三人称单数，用 has。"),
            _x("单项选择", "— ______ apples do you see? — Twelve.", "A. How many", "询问数量用 How many + 可数名词复数。"),
            _x("选词填空", "I like ______ (strawberry / strawberries).", "strawberries", "表示喜欢一类水果用复数，strawberry 变 y 为 i 加 es。"),
            _x("连词成句", "is / the / climbing / monkey / a / tree", "The monkey is climbing a tree.", "现在进行时结构：be + 动词-ing。"),
            _x("翻译", "The giraffe is very tall.", "长颈鹿非常高。", "very 修饰形容词 tall。"),
            _x("单项选择", "The grapes ______ purple.", "C. are", "grapes 是复数，be 动词用 are。"),
        ],
        "reading": _r(
            "At the Zoo",
            "记叙文",
            "Today is Sunday. Lily and her father go to the zoo. They see two elephants and three giraffes. The monkeys are funny. Lily likes the monkeys best. At noon, they eat oranges and bread under a big tree.",
            [
                ("When do Lily and her father go to the zoo?", "On Sunday.", "短文第一句 Today is Sunday 和 go to the zoo 表明时间。", None),
                ("How many giraffes do they see?", "Three.", "文中说 They see two elephants and three giraffes.", ["A. Two.", "B. Three.", "C. Five."]),
                ("What does Lily like best?", "The monkeys.", "文中说 Lily likes the monkeys best.", None),
            ],
        ),
        "writing": [
            _t("写话", "A Day at the Zoo", "写一写你参观动物园的经历，写出看到的动物、它们的样子或活动，不少于 6 句话。", 8, "按时间顺序写：什么时候去、看到什么、做了什么、心情怎样。", "参考词汇：elephant, giraffe, monkey, lion, funny, tall"),
            _t("状物", "My Favourite Fruit", "介绍你最喜欢的一种水果，写清颜色、味道和喜欢的原因，不少于 5 句话。", 8, "可用 It is... / It tastes... / I like it because... 等句型。", "参考词汇：apple, orange, strawberry, watermelon, sweet"),
        ],
    },
    "4A": {
        "theme": "职业、房间与校园生活",
        "words": [
            _w("doctor", "ˈdɒktə", "n.", "医生", "My aunt is a doctor.", plural="doctors"),
            _w("nurse", "nɜːs", "n.", "护士", "The nurse is kind to children.", plural="nurses"),
            _w("farmer", "ˈfɑːmə", "n.", "农民", "The farmer works on the farm.", plural="farmers"),
            _w("driver", "ˈdraɪvə", "n.", "司机", "He is a bus driver.", plural="drivers"),
            _w("kitchen", "ˈkɪtʃɪn", "n.", "厨房", "Mum is cooking in the kitchen.", plural="kitchens"),
            _w("bedroom", "ˈbedruːm", "n.", "卧室", "My bedroom is small but clean.", plural="bedrooms"),
            _w("weather", "ˈweðə", "n.", "天气", "What's the weather like today?"),
            _w("Wednesday", "ˈwenzdeɪ", "n.", "星期三", "We have art on Wednesday."),
        ],
        "phrases": [
            ("clean the room", "打扫房间"),
            ("on the farm", "在农场"),
            ("rainy day", "雨天"),
            ("have art class", "上美术课"),
        ],
        "sentences": [
            ("My mother is a nurse.", "我的妈妈是一名护士。"),
            ("There is a desk in my bedroom.", "我的卧室里有一张书桌。"),
            ("What's the weather like today?", "今天天气怎么样？"),
            ("We have art on Wednesday.", "我们星期三上美术课。"),
        ],
        "exercises": [
            _x("单项选择", "My father is ______ driver.", "B. a", "driver 是可数名词单数，用 a 表示“一名”。"),
            _x("单项选择", "There ______ a bed and two chairs in the room.", "A. is", "There be 句型遵循就近原则，靠近的是 a bed，用 is。"),
            _x("选词填空", "______ is the weather like today? (What / How)", "What", "固定句型 What's the weather like...?"),
            _x("连词成句", "is / my / a / mother / nurse", "My mother is a nurse.", "介绍职业用“主语 + is a + 职业”。"),
            _x("翻译", "We have art on Wednesday.", "我们星期三上美术课。", "on Wednesday 表示“在星期三”。"),
            _x("单项选择", "The farmer works ______ the farm.", "C. on", "on the farm 表示“在农场”。"),
        ],
        "reading": _r(
            "A Busy Morning",
            "记叙文",
            "It is Monday morning. My mother is a nurse. She goes to the hospital at seven. My father is a driver. He drives a bus. I go to school at seven thirty. We are all busy, but we are happy.",
            [
                ("What does the mother do?", "She is a nurse.", "短文第二句 My mother is a nurse 直接说明职业。", None),
                ("How does the father go to work?", "He drives a bus.", "文中说 He drives a bus.", ["A. By bus.", "B. By car.", "C. On foot."]),
                ("When does the writer go to school?", "At seven thirty.", "短文倒数第二句直接给出时间。", None),
            ],
        ),
        "writing": [
            _t("写人", "My Dream Job", "写一写你长大后想从事的职业，说明原因，不少于 6 句话。", 8, "先写职业，再写工作内容，最后写为什么想做这份工作。", "参考词汇：doctor, nurse, teacher, farmer, driver, help people"),
            _t("写景", "My Home", "介绍你的家，写一写房间的布置和你最喜欢的地方，不少于 6 句话。", 8, "可用 There is / There are... 和方位介词描述物品位置。", "参考词汇：bedroom, kitchen, desk, bed, window"),
        ],
    },
    "4B": {
        "theme": "衣物、农场与购物",
        "words": [
            _w("shirt", "ʃɜːt", "n.", "衬衫", "This shirt is too big.", plural="shirts"),
            _w("jacket", "ˈdʒækɪt", "n.", "夹克衫", "He is wearing a blue jacket.", plural="jackets"),
            _w("trousers", "ˈtraʊzəz", "n.", "裤子", "These trousers are too long."),
            _w("dress", "dres", "n.", "连衣裙", "The red dress is pretty.", plural="dresses"),
            _w("sheep", "ʃiːp", "n.", "绵羊", "The sheep are eating grass.", plural="sheep"),
            _w("cow", "kaʊ", "n.", "奶牛", "The cow gives us milk.", plural="cows"),
            _w("horse", "hɔːs", "n.", "马", "The horse can run fast.", plural="horses"),
            _w("tomato", "təˈmɑːtəʊ", "n.", "西红柿", "I like tomato soup.", plural="tomatoes"),
        ],
        "phrases": [
            ("try on", "试穿"),
            ("a pair of shoes", "一双鞋"),
            ("look after", "照顾"),
            ("how much", "多少钱"),
        ],
        "sentences": [
            ("These trousers are too long.", "这条裤子太长了。"),
            ("How much is this shirt?", "这件衬衫多少钱？"),
            ("The sheep are on the hill.", "绵羊在山坡上。"),
            ("I'd like a bowl of noodles.", "我想要一碗面条。"),
        ],
        "exercises": [
            _x("单项选择", "These trousers ______ too long.", "B. are", "trousers 通常作复数，be 动词用 are。"),
            _x("单项选择", "— ______ is this shirt? — It's fifty yuan.", "A. How much", "询问价格用 How much。"),
            _x("选词填空", "The farmer ______ (look / looks) after the sheep.", "looks", "主语 The farmer 是第三人称单数，动词加 s。"),
            _x("连词成句", "sheep / the / are / on / the / hill", "The sheep are on the hill.", "The sheep 单复数同形，这里 are 表示复数。"),
            _x("翻译", "I'd like a bowl of noodles.", "我想要一碗面条。", "a bowl of 表示“一碗”。"),
            _x("单项选择", "I can ______ this dress.", "C. try on", "try on 表示“试穿”，can 后接动词原形。"),
        ],
        "reading": _r(
            "Grandpa's Farm",
            "记叙文",
            "My grandpa has a small farm. There are six sheep, four cows and two horses on it. The sheep are white. The cows are black and white. Grandpa gets up early every day. I help him look after the animals on Sundays. I love the farm.",
            [
                ("How many sheep are on the farm?", "Six.", "文中说 There are six sheep... 直接给出数量。", ["A. Four.", "B. Six.", "C. Two."]),
                ("When does the writer help Grandpa?", "On Sundays.", "倒数第二句写 I help him... on Sundays。", None),
                ("What colour are the cows?", "Black and white.", "文中说 The cows are black and white.", None),
            ],
        ),
        "writing": [
            _t("写事", "A Visit to the Farm", "写一次你参观农场的经历，写清时间、看到的动物和做的事情，不少于 6 句话。", 8, "可按“时间—地点—活动—感受”的顺序来写。", "参考词汇：farm, sheep, cow, horse, feed, look after"),
            _t("写话", "My Clothes", "介绍你最喜欢的一套衣服，写清颜色、尺码和穿着场合，不少于 5 句话。", 8, "可用 I like... / It is... / I wear it... 等句型。", "参考词汇：shirt, jacket, trousers, dress, red, blue"),
        ],
    },
    "5A": {
        "theme": "日常作息与兴趣爱好",
        "words": [
            _w("always", "ˈɔːlweɪz", "adv.", "总是", "I always get up at six thirty."),
            _w("usually", "ˈjuːʒuəli", "adv.", "通常", "She usually walks to school."),
            _w("often", "ˈɒfn", "adv.", "经常", "We often play football after school."),
            _w("sometimes", "ˈsʌmtaɪmz", "adv.", "有时", "He sometimes watches TV at weekends."),
            _w("hobby", "ˈhɒbi", "n.", "爱好", "My hobby is reading.", plural="hobbies"),
            _w("dance", "dɑːns", "v.", "跳舞", "She can dance well."),
            _w("collect", "kəˈlekt", "v.", "收集", "I collect stamps."),
            _w("stamp", "stæmp", "n.", "邮票", "This stamp is from Canada.", plural="stamps"),
        ],
        "phrases": [
            ("get up", "起床"),
            ("play the piano", "弹钢琴"),
            ("go swimming", "去游泳"),
            ("once a week", "一周一次"),
        ],
        "sentences": [
            ("I always get up at six thirty.", "我总是在六点半起床。"),
            ("She often goes swimming on Sundays.", "她常常在星期天去游泳。"),
            ("What's your hobby?", "你的爱好是什么？"),
            ("My hobby is collecting stamps.", "我的爱好是收集邮票。"),
        ],
        "exercises": [
            _x("单项选择", "She ______ goes swimming on Sundays.", "B. often", "often 表示“经常”，符合一般现在时频率表达。"),
            _x("单项选择", "My hobby is ______ stamps.", "A. collecting", "is 后接动名词 collecting 作表语。"),
            _x("选词填空", "He ______ (go / goes) to school by bike every day.", "goes", "主语 He 是第三人称单数，go 变 goes。"),
            _x("连词成句", "always / I / get up / at six thirty", "I always get up at six thirty.", "频率副词 always 放在实义动词 get up 前。"),
            _x("翻译", "What's your hobby?", "你的爱好是什么？", "询问爱好用 What's your hobby?"),
            _x("单项选择", "We play football ______ a week.", "C. three times", "表示频率用“基数词 + times + a week”。"),
        ],
        "reading": _r(
            "Lin Tao's Weekend",
            "记叙文",
            "Lin Tao is a student. He is always busy at weekends. On Saturday morning, he usually does his homework. In the afternoon, he often plays basketball with his friends. On Sunday, he sometimes goes to the library. He likes reading storybooks. He is never late for school.",
            [
                ("What does Lin Tao usually do on Saturday morning?", "He usually does his homework.", "第二句直接写明 Saturday morning 的活动。", None),
                ("How often does he go to the library?", "Sometimes.", "文中说 On Sunday, he sometimes goes to the library.", ["A. Always.", "B. Often.", "C. Sometimes."]),
                ("What does he like doing?", "He likes reading storybooks.", "倒数第二句 He likes reading storybooks.", None),
            ],
        ),
        "writing": [
            _t("写事", "My Weekend", "写一写你的周末生活，使用 always、usually、often、sometimes 等频率副词，不少于 7 句话。", 8, "按星期六、星期天的顺序写，注意动词第三人称单数和频率副词的位置。", "参考句型：On Saturday morning, I usually... / I sometimes..."),
            _t("写话", "My Hobby", "介绍你的爱好，写清你什么时候做、和谁一起做、为什么喜欢它，不少于 6 句话。", 8, "开头点明爱好，中间写具体活动，结尾写感受。", "参考词汇：hobby, reading, drawing, swimming, collecting stamps"),
        ],
    },
    "5B": {
        "theme": "季节、旅行与健康生活",
        "words": [
            _w("travel", "ˈtrævl", "v.", "旅行", "I want to travel to Beijing."),
            _w("season", "ˈsiːzn", "n.", "季节", "Autumn is my favourite season.", plural="seasons"),
            _w("spring", "sprɪŋ", "n.", "春天", "Flowers come out in spring."),
            _w("summer", "ˈsʌmə", "n.", "夏天", "We often swim in summer."),
            _w("autumn", "ˈɔːtəm", "n.", "秋天", "The leaves turn yellow in autumn."),
            _w("winter", "ˈwɪntə", "n.", "冬天", "It often snows in winter."),
            _w("exercise", "ˈeksəsaɪz", "n.", "锻炼；练习", "Exercise is good for our health."),
            _w("healthy", "ˈhelθi", "adj.", "健康的", "We should eat healthy food."),
        ],
        "phrases": [
            ("go on a trip", "去旅行"),
            ("take photos", "拍照"),
            ("be good for", "对……有益"),
            ("twice a week", "一周两次"),
        ],
        "sentences": [
            ("Which season do you like best? I like autumn best.", "你最喜欢哪个季节？我最喜欢秋天。"),
            ("We should exercise every day.", "我们应该每天锻炼。"),
            ("Don't play in the street.", "不要在街上玩耍。"),
            ("I'm going to visit my grandparents.", "我打算去看望我的祖父母。"),
        ],
        "exercises": [
            _x("单项选择", "— Which season do you like best? — I like ______ best.", "B. autumn", "问句询问最喜欢的季节，答语选季节名称 autumn。"),
            _x("单项选择", "We ______ exercise every day.", "A. should", "should 表示“应该”，后接动词原形。"),
            _x("选词填空", "Don't ______ (play / plays) in the street.", "play", "Don't 后接动词原形。"),
            _x("连词成句", "going / I'm / to / visit / my / grandparents", "I'm going to visit my grandparents.", "be going to 表示打算做某事。"),
            _x("翻译", "Exercise is good for our health.", "锻炼对我们的健康有益。", "be good for 表示“对……有益”。"),
            _x("单项选择", "We take photos ______ the trip.", "C. on", "on the trip 表示“在旅行中”。"),
        ],
        "reading": _r(
            "The Four Seasons",
            "说明文",
            "There are four seasons in a year. In spring, it is warm and flowers are beautiful. In summer, it is hot. Children like swimming and eating ice cream. In autumn, the weather is cool and farmers are busy. In winter, it is cold. People wear warm clothes and make snowmen. I like all the seasons.",
            [
                ("What is the weather like in spring?", "It is warm.", "第二句说 In spring, it is warm... 直接给出。", None),
                ("What do children like doing in summer?", "They like swimming and eating ice cream.", "第三句写明孩子们夏天喜欢的活动。", ["A. Making snowmen.", "B. Swimming and eating ice cream.", "C. Flying kites."]),
                ("Why are farmers busy in autumn?", "Because it is the harvest season.", "根据秋天农民忙碌的常识和短文语境可推断，秋天是收获的季节。", None),
            ],
        ),
        "writing": [
            _t("写景", "My Favourite Season", "介绍你最喜欢的季节，写清天气、景色和活动，不少于 7 句话。", 8, "按“季节名称—天气—景色—活动—感受”展开。", "参考词汇：warm, hot, cool, cold, flowers, snow, swim"),
            _t("写话", "A Healthy Life", "写一写怎样过健康的生活，写出饮食、运动和作息方面的做法，不少于 6 句话。", 8, "可使用 should / shouldn't 提出建议。", "参考词汇：healthy food, exercise, early, sleep, fruit, vegetables"),
        ],
    },
    "6A": {
        "theme": "梦想、问路与环境保护",
        "words": [
            _w("scientist", "ˈsaɪəntɪst", "n.", "科学家", "I want to be a scientist.", plural="scientists"),
            _w("engineer", "ˌendʒɪˈnɪə", "n.", "工程师", "Her father is an engineer.", plural="engineers"),
            _w("pilot", "ˈpaɪlət", "n.", "飞行员", "He is going to be a pilot.", plural="pilots"),
            _w("astronaut", "ˈæstrənɔːt", "n.", "宇航员", "The astronaut works in space.", plural="astronauts"),
            _w("future", "ˈfjuːtʃə", "n.", "未来", "What will you do in the future?"),
            _w("plan", "plæn", "n.", "计划", "We have a plan for the weekend.", plural="plans"),
            _w("protect", "prəˈtekt", "v.", "保护", "We should protect the environment."),
            _w("environment", "ɪnˈvaɪrənmənt", "n.", "环境", "Everyone should care for the environment."),
        ],
        "phrases": [
            ("grow up", "长大"),
            ("be going to", "打算；将要"),
            ("take a bus", "乘公共汽车"),
            ("turn left", "向左转"),
        ],
        "sentences": [
            ("What are you going to be? I'm going to be a scientist.", "你打算成为什么？我打算成为一名科学家。"),
            ("Turn left at the cinema.", "在电影院向左转。"),
            ("We should protect our environment.", "我们应该保护环境。"),
            ("She is going to visit Beijing next week.", "她打算下周去北京。"),
        ],
        "exercises": [
            _x("单项选择", "— What are you going to be? — I'm going to be ______ engineer.", "B. an", "engineer 以元音音素开头，用 an。"),
            _x("单项选择", "Turn left ______ the cinema.", "A. at", "at the cinema 表示“在电影院这个地点”。"),
            _x("选词填空", "We should ______ (protect / protects) our environment.", "protect", "should 后接动词原形。"),
            _x("连词成句", "is / she / going / to / visit / Beijing", "She is going to visit Beijing.", "be going to + 动词原形 表示打算。"),
            _x("翻译", "What will you do in the future?", "你将来想做什么？", "in the future 表示“在未来”。"),
            _x("单项选择", "The astronaut works ______ space.", "C. in", "in space 表示“在太空中”。"),
        ],
        "reading": _r(
            "My Dream",
            "记叙文",
            "My name is Chen Jie. I have a dream. I want to be a scientist in the future. I like science very much. Every day I read science books and do experiments with my teacher. I also want to protect the environment. I will study hard to make my dream come true.",
            [
                ("What does Chen Jie want to be?", "She wants to be a scientist.", "第二句直接点明梦想是成为科学家。", None),
                ("What does she do every day?", "She reads science books and does experiments.", "第四句写明每天做的事情。", ["A. Plays football.", "B. Reads science books and does experiments.", "C. Watches TV."]),
                ("How will she make her dream come true?", "She will study hard.", "最后一句直接回答。", None),
            ],
        ),
        "writing": [
            _t("写话", "My Dream", "写一写你的梦想职业，说明你为什么选择它以及你打算怎样努力，不少于 8 句话。", 10, "按“梦想是什么—原因—现在的行动—未来期待”来写。", "参考句型：I want to be... / Because... / I'm going to..."),
            _t("应用文", "How to Keep Our City Clean", "写几条让城市保持整洁的建议，用上 should / shouldn't，不少于 6 句话。", 8, "可以分条提出建议，如不乱扔垃圾、多植树、少开车等。", "参考词汇：rubbish, plant trees, ride a bike, clean, protect"),
        ],
    },
    "6B": {
        "theme": "过去经历、成长与毕业",
        "words": [
            _w("go", "ɡəʊ", "v.", "去", "I went to the park last Sunday.", past="went"),
            _w("see", "siː", "v.", "看见", "We saw many birds in the forest.", past="saw"),
            _w("buy", "baɪ", "v.", "买", "She bought a gift for her mother.", past="bought"),
            _w("eat", "iːt", "v.", "吃", "We ate noodles for lunch yesterday.", past="ate"),
            _w("feel", "fiːl", "v.", "感觉", "I felt very excited.", past="felt"),
            _w("become", "bɪˈkʌm", "v.", "变成；成为", "He became a good helper.", past="became"),
            _w("learn", "lɜːn", "v.", "学习", "We learnt a lot from the book.", past="learnt"),
            _w("meet", "miːt", "v.", "遇见", "I met my old friend at the party.", past="met"),
        ],
        "phrases": [
            ("last weekend", "上周末"),
            ("take part in", "参加"),
            ("say goodbye to", "向……告别"),
            ("grow up", "长大"),
        ],
        "sentences": [
            ("I went to the park last Sunday.", "上周日我去了公园。"),
            ("She bought a gift for her mother.", "她给妈妈买了一份礼物。"),
            ("We took part in a sports meeting.", "我们参加了一场运动会。"),
            ("I will never forget my primary school life.", "我永远不会忘记我的小学生活。"),
        ],
        "exercises": [
            _x("单项选择", "I ______ to the park last Sunday.", "B. went", "last Sunday 是一般过去时标志，go 的过去式是 went。"),
            _x("单项选择", "She ______ a gift for her mother yesterday.", "A. bought", "yesterday 用一般过去时，buy 的过去式是 bought。"),
            _x("选词填空", "We ______ (eat / ate) noodles for lunch yesterday.", "ate", "yesterday 提示一般过去时，eat 的过去式是 ate。"),
            _x("连词成句", "part / we / in / took / a sports meeting", "We took part in a sports meeting.", "took part in 表示“参加”。"),
            _x("翻译", "I felt very excited.", "我感到非常兴奋。", "felt 是 feel 的过去式。"),
            _x("单项选择", "I will never forget ______ primary school life.", "C. my", "my 修饰 primary school life，表示“我的小学生活”。"),
        ],
        "reading": _r(
            "Last Weekend",
            "记叙文",
            "Last Saturday, my parents and I went to the countryside. We saw green hills and a small river. At noon, we ate rice and fish at a farmer's home. In the afternoon, I helped the farmer feed the chickens. In the evening, we went home by car. I was tired but very happy.",
            [
                ("Where did they go last Saturday?", "They went to the countryside.", "第一句直接写明去了乡村。", None),
                ("What did they eat at noon?", "They ate rice and fish.", "第三句 At noon, we ate rice and fish... 给出答案。", ["A. Bread and milk.", "B. Rice and fish.", "C. Noodles and eggs."]),
                ("How did they go home?", "By car.", "倒数第二句 went home by car 表明方式。", None),
            ],
        ),
        "writing": [
            _t("写事", "A Memorable Day", "写一写你难忘的一天，用一般过去时交代时间、地点、经过和感受，不少于 8 句话。", 10, "按时间顺序写，正确使用动词过去式，最后写自己的感受。", "参考词汇：last weekend, went, saw, ate, felt, happy"),
            _t("应用文", "A Letter to My Teacher", "给你的老师写一封简短的英文信，表达感谢和祝福，不少于 6 句话。", 8, "注意书信格式：称呼、正文、落款；可使用 Thank you for... / I will... 等句型。", "参考句型：Dear Miss Li, Thank you for... / Best wishes, ..."),
        ],
    },
}
