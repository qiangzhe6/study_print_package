"""Math content for grades 1-6: real worksheet extraction plus original practice.

Two kinds of material are produced here:

* ``计算练习`` - arithmetic expressions extracted from the user's real PDF
  worksheets.  Answers are calculated by :func:`safe_calculate` (an AST based
  evaluator, never :func:`eval`), so every published answer is machine checked.
* ``应用题`` / ``思维综合题`` - a small set of real word problems whose answers
  were verified by hand, plus original problems written for this project for
  the grades/semesters where the reference folder has no answer key.

Every record carries an explicit provenance statement.  Real material is
``用户提供``; original material is ``原创生成``.  Nothing here claims to be an
official textbook text.
"""

from __future__ import annotations

import ast
import random
import re
from decimal import Decimal
from pathlib import Path

# ---------------------------------------------------------------------------
# Real word problems (user-provided PDF, answers verified by hand)
# ---------------------------------------------------------------------------

REAL_WORD_PROBLEM_SOURCE = "一年级上册拓展题.pdf"

REAL_WORD_PROBLEMS: dict[str, list[dict]] = {
    "1A": [
        {
            "stem": "哥哥有4个苹果，姐姐有3个苹果，弟弟有8个苹果。哥哥给弟弟1个后，弟弟吃了3个，这时谁的苹果最多？",
            "answer": "弟弟最多（哥哥3个，姐姐3个，弟弟6个）。",
            "explanation": "哥哥给弟弟1个后，弟弟有9个；弟弟吃了3个，还剩6个。哥哥剩3个，姐姐3个，所以弟弟最多。",
            "question_type": "思维综合题",
            "unit_name": "6~10的认识和加减法",
            "knowledge_tags": ["加减法", "比较"],
            "difficulty": "intermediate",
        },
        {
            "stem": "小明今年6岁，小强今年4岁，2年后小明比小强大几岁？",
            "answer": "2岁。",
            "explanation": "两人的年龄差不变，6-4=2（岁）。",
            "question_type": "应用题",
            "unit_name": "20以内的进位加法",
            "knowledge_tags": ["年龄问题", "差不变"],
            "difficulty": "basic",
        },
        {
            "stem": "同学们排队做操，小明前面有4个人，后面有4个人，这一队一共有多少人？",
            "answer": "9人。",
            "explanation": "前面4人加后面4人，再加上小明自己，4+4+1=9（人）。",
            "question_type": "应用题",
            "unit_name": "11~20各数的认识",
            "knowledge_tags": ["排队问题"],
            "difficulty": "basic",
        },
        {
            "stem": "有一本书，小华第一天看了2页，以后每一天都比前一天多看2页，第4天看了多少页？",
            "answer": "8页。",
            "explanation": "第1天2页，第2天4页，第3天6页，第4天8页。",
            "question_type": "思维综合题",
            "unit_name": "20以内的进位加法",
            "knowledge_tags": ["找规律"],
            "difficulty": "intermediate",
        },
        {
            "stem": "同学们排队做操，从前面数小明排第4，从后面数小明排第5，这一队一共有多少人？",
            "answer": "8人。",
            "explanation": "小明被数了两次，4+5-1=8（人）。",
            "question_type": "思维综合题",
            "unit_name": "11~20各数的认识",
            "knowledge_tags": ["排队问题", "重叠"],
            "difficulty": "intermediate",
        },
        {
            "stem": "有8个皮球，如果男生每人发一个，就多2个；如果女生每人发一个，就少2个。男生有多少人？女生有多少人？",
            "answer": "男生6人，女生10人。",
            "explanation": "男生人数比8少2，是6人；女生人数比8多2，是10人。",
            "question_type": "思维综合题",
            "unit_name": "6~10的认识和加减法",
            "knowledge_tags": ["加减法", "逆推"],
            "difficulty": "intermediate",
        },
        {
            "stem": "老师给9个三好学生每人发一朵花，还多出1朵红花，老师一共有多少朵红花？",
            "answer": "10朵。",
            "explanation": "9+1=10（朵）。",
            "question_type": "应用题",
            "unit_name": "6~10的认识和加减法",
            "knowledge_tags": ["加法"],
            "difficulty": "basic",
        },
        {
            "stem": "有5个同学投沙包，老师如果发给每人2个沙包就差1个，老师一共有多少个沙包？",
            "answer": "9个。",
            "explanation": "5人每人2个需要10个，差1个，所以有10-1=9（个）。",
            "question_type": "应用题",
            "unit_name": "6~10的认识和加减法",
            "knowledge_tags": ["乘法初步", "加减法"],
            "difficulty": "intermediate",
        },
        {
            "stem": "刚刚有9本书，爸爸又给他买了5本，小明借去2本，刚刚还有几本书？",
            "answer": "12本。",
            "explanation": "9+5-2=12（本）。",
            "question_type": "应用题",
            "unit_name": "20以内的进位加法",
            "knowledge_tags": ["连加连减"],
            "difficulty": "basic",
        },
        {
            "stem": "小林吃了8块饼干后，现在还有4块饼干，小林原来有多少块饼干？",
            "answer": "12块。",
            "explanation": "吃了的加上剩下的，8+4=12（块）。",
            "question_type": "应用题",
            "unit_name": "20以内的进位加法",
            "knowledge_tags": ["逆推", "加法"],
            "difficulty": "basic",
        },
        {
            "stem": "哥哥送给弟弟5支铅笔后，还剩6支，哥哥原来有几支铅笔？",
            "answer": "11支。",
            "explanation": "送出的加上剩下的，5+6=11（支）。",
            "question_type": "应用题",
            "unit_name": "20以内的进位加法",
            "knowledge_tags": ["逆推", "加法"],
            "difficulty": "basic",
        },
        {
            "stem": "第二中队有8名男同学，女同学的人数跟男同学同样多，第二中队一共有多少名同学？",
            "answer": "16名。",
            "explanation": "女同学也有8名，8+8=16（名）。",
            "question_type": "应用题",
            "unit_name": "20以内的进位加法",
            "knowledge_tags": ["同样多", "加法"],
            "difficulty": "basic",
        },
        {
            "stem": "大华和小刚每人有10张画片，大华给小刚2张后，小刚比大华多几张？",
            "answer": "4张。",
            "explanation": "大华剩8张，小刚有12张，12-8=4（张）。",
            "question_type": "思维综合题",
            "unit_name": "20以内的退位减法",
            "knowledge_tags": ["移多补少"],
            "difficulty": "intermediate",
        },
        {
            "stem": "猫妈妈给小白5条鱼，给小花4条鱼，小白和小花一共吃了6条，它们还有几条鱼？",
            "answer": "3条。",
            "explanation": "一共有5+4=9（条），吃了6条，还剩9-6=3（条）。",
            "question_type": "应用题",
            "unit_name": "20以内的退位减法",
            "knowledge_tags": ["连加连减"],
            "difficulty": "basic",
        },
        {
            "stem": "同学们到体育馆借球，一班借了9只，二班借了6只。体育馆的球一共减少了几只？",
            "answer": "15只。",
            "explanation": "9+6=15（只）。",
            "question_type": "应用题",
            "unit_name": "20以内的进位加法",
            "knowledge_tags": ["加法"],
            "difficulty": "basic",
        },
        {
            "stem": "明明从布袋里拿出5个白皮球和5个花皮球后，白皮球剩下10个，花皮球剩下5个。布袋里原来有白皮球多少个？花皮球多少个？",
            "answer": "白皮球15个，花皮球10个。",
            "explanation": "白皮球原来有10+5=15（个），花皮球原来有5+5=10（个）。",
            "question_type": "应用题",
            "unit_name": "20以内的进位加法",
            "knowledge_tags": ["逆推", "加法"],
            "difficulty": "intermediate",
        },
        {
            "stem": "芳芳做了14朵花，晶晶做了8朵花，芳芳给晶晶几朵花，两人的花就一样多？",
            "answer": "3朵。",
            "explanation": "芳芳比晶晶多14-8=6（朵），把多出的6朵平均分成两份，给晶晶3朵。",
            "question_type": "思维综合题",
            "unit_name": "20以内的退位减法",
            "knowledge_tags": ["移多补少"],
            "difficulty": "advanced",
        },
    ],
}


# ---------------------------------------------------------------------------
# Original word problems, 6-8 per semester, answers verified
# ---------------------------------------------------------------------------

def _p(stem, answer, explanation, unit_name, tags, difficulty="basic", question_type="应用题"):
    return {
        "stem": stem,
        "answer": answer,
        "explanation": explanation,
        "question_type": question_type,
        "unit_name": unit_name,
        "knowledge_tags": tags,
        "difficulty": difficulty,
    }


ORIGINAL_WORD_PROBLEMS: dict[str, list[dict]] = {
    "1A": [
        _p("小明有8支铅笔，妈妈又买了5支，现在一共有多少支铅笔？", "13支。", "8+5=13（支）。", "20以内的进位加法", ["加法"]),
        _p("树上有12只小鸟，飞走了4只，树上还剩多少只小鸟？", "8只。", "12-4=8（只）。", "20以内的退位减法", ["减法"]),
        _p("盘子里有6个苹果，吃了2个，又放进3个，现在有多少个苹果？", "7个。", "6-2+3=7（个）。", "6~10的认识和加减法", ["连加连减"], "intermediate"),
        _p("小明今年6岁，哥哥比他大4岁，哥哥今年几岁？", "10岁。", "6+4=10（岁）。", "20以内的进位加法", ["年龄问题"]),
        _p("钟面上时针指向3，分针指向12，现在是几时？", "3时。", "分针指向12，时针指向3，就是3时。", "认识钟表", ["整时"]),
        _p("有9个红球和7个黄球，一共有多少个球？", "16个。", "9+7=16（个）。", "20以内的进位加法", ["加法"]),
    ],
    "1B": [
        _p("有15个气球，送出8个，还剩多少个？", "7个。", "15-8=7（个）。", "20以内的退位减法", ["退位减法"]),
        _p("妈妈买了3元5角的笔记本，付了5元，应找回多少钱？", "1元5角。", "5元-3元5角=1元5角。", "认识人民币", ["人民币", "减法"], "intermediate"),
        _p("45里面有4个十和几个一？", "5个一。", "45=40+5，所以有4个十和5个一。", "100以内数的认识", ["数位"]),
        _p("小华有28张画片，比小明多6张，小明有多少张画片？", "22张。", "28-6=22（张）。", "100以内的加法和减法（一）", ["减法"]),
        _p("一本书12元，一支笔5元，买一本书和一支笔一共要多少钱？", "17元。", "12+5=17（元）。", "100以内的加法和减法（一）", ["加法"]),
        _p("小红折了24只纸鹤，小兰折了9只，两人一共折了多少只？", "33只。", "24+9=33（只）。", "100以内的加法和减法（一）", ["加法"]),
    ],
    "2A": [
        _p("二（1）班有男生23人，女生19人，全班一共有多少人？", "42人。", "23+19=42（人）。", "100以内的加法和减法（二）", ["加法"]),
        _p("一根绳子长15米，剪去7米，还剩多少米？", "8米。", "15-7=8（米）。", "100以内的加法和减法（二）", ["减法"]),
        _p("每盘放4个苹果，6盘一共放多少个苹果？", "24个。", "4×6=24（个）。", "表内乘法（一）", ["乘法"]),
        _p("一支铅笔长18厘米，用去5厘米，还剩多少厘米？", "13厘米。", "18-5=13（厘米）。", "长度单位", ["长度", "减法"]),
        _p("小明每天读5页书，7天一共读多少页？", "35页。", "5×7=35（页）。", "表内乘法（二）", ["乘法"]),
        _p("有36个桃子，平均放在4个盘子里，每盘放几个？", "9个。", "36÷4=9（个）。", "表内除法", ["除法"]),
    ],
    "2B": [
        _p("有42块糖，平均分给6个小朋友，每人分几块？", "7块。", "42÷6=7（块）。", "表内除法（一）", ["除法"]),
        _p("每盒装8个鸡蛋，5盒一共装多少个鸡蛋？", "40个。", "8×5=40（个）。", "表内除法（二）", ["乘法"]),
        _p("24除以4，再乘3，结果是多少？", "18。", "24÷4=6，6×3=18。", "混合运算", ["混合运算"], "intermediate"),
        _p("一袋大米重25千克，吃了8千克，还剩多少千克？", "17千克。", "25-8=17（千克）。", "克和千克", ["质量单位"]),
        _p("学校有320名学生，其中女生150名，男生有多少名？", "170名。", "320-150=170（名）。", "万以内数的认识", ["减法"]),
        _p("35个同学去划船，每条船坐6人，至少需要几条船？", "6条。", "35÷6=5（条）……5（人），剩下的5人还要1条船，所以至少6条。", "有余数的除法", ["有余数除法", "进一法"], "intermediate"),
    ],
    "3A": [
        _p("学校图书馆有故事书860本，科技书540本，两种书一共有多少本？", "1400本。", "860+540=1400（本）。", "万以内的加法和减法（一）", ["加法"]),
        _p("一辆客车上午行驶245千米，下午行驶198千米，全天一共行驶多少千米？", "443千米。", "245+198=443（千米）。", "万以内的加法和减法（二）", ["加法"]),
        _p("每箱牛奶24元，买3箱需要多少元？", "72元。", "24×3=72（元）。", "多位数乘一位数", ["乘法"]),
        _p("一个长方形长8厘米，宽5厘米，它的周长是多少厘米？", "26厘米。", "（8+5）×2=26（厘米）。", "长方形和正方形", ["周长"], "intermediate"),
        _p("把一个月饼平均分成4份，吃了1份，还剩几分之几？", "3/4。", "1-1/4=3/4。", "分数的初步认识", ["分数"], "intermediate"),
        _p("小明7:30到校，路上用了25分钟，他几时几分从家出发？", "7时5分。", "7:30往前推25分钟是7:05。", "时、分、秒", ["时间计算"], "intermediate"),
    ],
    "3B": [
        _p("有96个苹果，平均装在8个箱子里，每箱装多少个？", "12个。", "96÷8=12（个）。", "除数是一位数的除法", ["除法"]),
        _p("每排种14棵树，种了12排，一共种多少棵树？", "168棵。", "14×12=168（棵）。", "两位数乘两位数", ["乘法"]),
        _p("一个正方形的边长是9分米，它的面积是多少平方分米？", "81平方分米。", "9×9=81（平方分米）。", "面积", ["正方形面积"]),
        _p("一块长方形菜地长12米，宽6米，面积是多少平方米？", "72平方米。", "12×6=72（平方米）。", "面积", ["长方形面积"]),
        _p("2024年是闰年，这一年的二月有多少天？", "29天。", "闰年的二月有29天。", "年、月、日", ["平年闰年"]),
        _p("一本笔记本3.5元，一支笔1.5元，买一本笔记本和一支笔一共多少元？", "5元。", "3.5+1.5=5（元）。", "小数的初步认识", ["小数加法"], "intermediate"),
    ],
    "4A": [
        _p("某小学有学生1268人，老师86人，全校师生一共有多少人？", "1354人。", "1268+86=1354（人）。", "大数的认识", ["加法"]),
        _p("每套校服128元，学校买45套，一共需要多少元？", "5760元。", "128×45=5760（元）。", "三位数乘两位数", ["乘法"], "intermediate"),
        _p("720本书平均分给40个班，每个班分到多少本？", "18本。", "720÷40=18（本）。", "除数是两位数的除法", ["除法"]),
        _p("一个直角是多少度？", "90度。", "直角是90°。", "角的度量", ["角"]),
        _p("一辆汽车每小时行85千米，12小时行多少千米？", "1020千米。", "85×12=1020（千米）。", "三位数乘两位数", ["乘法"]),
        _p("烙一张饼需要4分钟（正、反面各2分钟），一次最多烙2张，烙3张饼至少需要几分钟？", "6分钟。", "先烙两张的正面，再烙第一张反面和第二张的反面……合理安排后最少6分钟。", "数学广角——优化", ["烙饼问题"], "advanced", "思维综合题"),
    ],
    "4B": [
        _p("学校买5个足球，每个68元，付了400元，应找回多少元？", "60元。", "68×5=340（元），400-340=60（元）。", "四则运算", ["混合运算"], "intermediate"),
        _p("用简便方法计算25×36，结果是多少？", "900。", "25×36=25×4×9=100×9=900。", "运算定律", ["乘法结合律"], "intermediate"),
        _p("一个三角形两个角分别是45°和65°，第三个角是多少度？", "70度。", "180-45-65=70（度）。", "三角形", ["三角形内角和"], "intermediate"),
        _p("3.6+2.45的结果是多少？", "6.05。", "3.60+2.45=6.05。", "小数的加法和减法", ["小数加法"]),
        _p("鸡兔同笼，共有8个头、26条腿，鸡和兔各有多少只？", "鸡3只，兔5只。", "假设全是鸡，腿有16条，少了10条；每只兔比鸡多2条腿，10÷2=5只兔，鸡有3只。", "数学广角——鸡兔同笼", ["鸡兔同笼", "假设法"], "advanced", "思维综合题"),
        _p("小明身高1.45米，比小华高0.12米，小华身高多少米？", "1.33米。", "1.45-0.12=1.33（米）。", "小数的加法和减法", ["小数减法"], "intermediate"),
    ],
    "5A": [
        _p("每千克苹果6.8元，买2.5千克需要多少元？", "17元。", "6.8×2.5=17（元）。", "小数乘法", ["小数乘法"], "intermediate"),
        _p("一辆汽车0.5小时行30千米，每小时行多少千米？", "60千米。", "30÷0.5=60（千米）。", "小数除法", ["小数除法"], "intermediate"),
        _p("解方程：x+3.5=9.2，x是多少？", "x=5.7。", "x=9.2-3.5=5.7。", "简易方程", ["解方程"], "intermediate"),
        _p("一个平行四边形底8厘米，高5厘米，面积是多少平方厘米？", "40平方厘米。", "8×5=40（平方厘米）。", "多边形的面积", ["平行四边形面积"]),
        _p("一条路长100米，每隔10米栽一棵树（两端都栽），一共栽多少棵？", "11棵。", "100÷10=10（段），两端都栽要加1，10+1=11（棵）。", "数学广角——植树问题", ["植树问题"], "intermediate", "思维综合题"),
        _p("妈妈买3.5千克香蕉，每千克4.8元，一共花多少元？", "16.8元。", "3.5×4.8=16.8（元）。", "小数乘法", ["小数乘法"], "intermediate"),
    ],
    "5B": [
        _p("24的因数一共有几个？", "8个。", "24的因数有1、2、3、4、6、8、12、24，共8个。", "因数与倍数", ["因数"], "intermediate"),
        _p("一个长方体长5厘米、宽4厘米、高3厘米，体积是多少立方厘米？", "60立方厘米。", "5×4×3=60（立方厘米）。", "长方体和正方体", ["长方体体积"]),
        _p("一个正方体棱长4分米，表面积是多少平方分米？", "96平方分米。", "4×4×6=96（平方分米）。", "长方体和正方体", ["正方体表面积"], "intermediate"),
        _p("把3/4和5/6通分，最小的公分母是多少？", "12。", "4和6的最小公倍数是12。", "分数的意义和性质", ["通分"], "intermediate"),
        _p("1/2+1/3的结果是多少？", "5/6。", "1/2=3/6，1/3=2/6，3/6+2/6=5/6。", "分数的加法和减法", ["异分母分数加法"], "intermediate"),
        _p("有9个零件，其中1个次品略轻，用天平至少称几次能找到？", "2次。", "把9个分成3、3、3，先称两组；确定次品在哪一组后再称一次，共2次。", "数学广角——找次品", ["找次品"], "advanced", "思维综合题"),
    ],
    "6A": [
        _p("一根绳子长12米，用去1/3，用去多少米？", "4米。", "12×1/3=4（米）。", "分数乘法", ["分数乘法"]),
        _p("六年级有120人，其中男生占3/5，男生有多少人？", "72人。", "120×3/5=72（人）。", "分数乘法", ["分数乘法"]),
        _p("把30按2:3分给甲、乙，甲分得多少？", "12。", "总份数是5份，每份30÷5=6，甲分得2份，6×2=12。", "比", ["按比分配"], "intermediate"),
        _p("一个圆的半径是3厘米，周长是多少厘米？（π取3.14）", "18.84厘米。", "2×3.14×3=18.84（厘米）。", "圆", ["圆的周长"]),
        _p("一个圆的直径是8厘米，面积是多少平方厘米？（π取3.14）", "50.24平方厘米。", "半径是4厘米，3.14×4×4=50.24（平方厘米）。", "圆", ["圆的面积"], "intermediate"),
        _p("一件商品原价200元，打八折出售，现价多少元？", "160元。", "200×80%=160（元）。", "百分数（一）", ["折扣"], "intermediate"),
    ],
    "6B": [
        _p("气温从-3℃上升到5℃，上升了多少摄氏度？", "8℃。", "5-(-3)=8（℃）。", "负数", ["正负数"]),
        _p("一件商品原价300元，现价240元，打了几折？", "八折。", "240÷300=0.8=80%，即八折。", "百分数（二）", ["折扣"], "intermediate"),
        _p("一个圆柱底面半径2厘米，高5厘米，体积是多少立方厘米？（π取3.14）", "62.8立方厘米。", "3.14×2×2×5=62.8（立方厘米）。", "圆柱与圆锥", ["圆柱体积"], "intermediate"),
        _p("一个圆锥底面积12平方厘米，高6厘米，体积是多少立方厘米？", "24立方厘米。", "1/3×12×6=24（立方厘米）。", "圆柱与圆锥", ["圆锥体积"], "intermediate"),
        _p("在一幅比例尺是1:100000的地图上，量得两地距离3厘米，实际距离是多少千米？", "3千米。", "3×100000=300000（厘米）=3（千米）。", "比例", ["比例尺"], "intermediate"),
        _p("买4支同样的笔用20元，买7支需要多少元？", "35元。", "每支20÷4=5（元），7支5×7=35（元）。", "比例", ["正比例"], "intermediate"),
    ],
}


# ---------------------------------------------------------------------------
# Real calculation worksheets
# ---------------------------------------------------------------------------

CALCULATION_SOURCES: list[dict] = [
    {"filename": "专项练习一.pdf", "grade": 1, "semester": "上册", "unit_name": "1~5的认识和加减法", "limit": 40},
    {"filename": "100以内两位数与一位数 全进位加法 50页.pdf", "grade": 1, "semester": "下册", "unit_name": "100以内的加法和减法（一）", "limit": 60},
    {"filename": "100以内两位数与一位数 全退位减法 50页.pdf", "grade": 1, "semester": "下册", "unit_name": "100以内的加法和减法（一）", "limit": 60},
    {"filename": "100以内两位数与一位数 连加连减 50页.pdf", "grade": 1, "semester": "下册", "unit_name": "100以内的加法和减法（一）", "limit": 60},
    {"filename": "一年级期末计算题(1).pdf", "grade": 1, "semester": "下册", "unit_name": "总复习", "limit": 60},
    {"filename": "73--100以内 两位数与两位数 全进位加法口算 32页.pdf", "grade": 2, "semester": "上册", "unit_name": "100以内的加法和减法（二）", "limit": 40},
    {"filename": "73--100以内 两位数与两位数 全退位减法口算 32页.pdf", "grade": 2, "semester": "上册", "unit_name": "100以内的加法和减法（二）", "limit": 40},
    {"filename": "1000以内的加法-10页 (1).pdf", "grade": 2, "semester": "下册", "unit_name": "万以内数的认识", "limit": 40},
    {"filename": "1000以内的减法-10页 (1).pdf", "grade": 2, "semester": "下册", "unit_name": "万以内数的认识", "limit": 40},
    {"filename": "1000以内的加减法-10页 (1).pdf", "grade": 2, "semester": "下册", "unit_name": "万以内数的认识", "limit": 40},
    {"filename": "三年级上册数学同步课本加减乘除混合运算脱式计算.pdf", "grade": 3, "semester": "上册", "unit_name": "混合运算", "limit": 80},
    {"filename": "3.1-05小学数学23二三年级一千1000以内连加连减混合运算电子稿版31页共1364题无答案.pdf", "grade": 3, "semester": "上册", "unit_name": "万以内的加法和减法（二）", "limit": 60},
    {"filename": "简单的四则混合横式口算b版  （无括号） 50页.pdf", "grade": 4, "semester": "上册", "unit_name": "四则运算", "limit": 60},
    {"filename": "简单的四则混合横式口算c版  （含括号） 50页.pdf", "grade": 4, "semester": "下册", "unit_name": "四则运算", "limit": 60},
    {"filename": "简单的四则混合脱式计算 50页.pdf", "grade": 4, "semester": "下册", "unit_name": "四则运算", "limit": 60},
]


# ---------------------------------------------------------------------------
# Original calculation generation (semesters without a real text-layer sheet)
# ---------------------------------------------------------------------------

ORIGINAL_CALCULATION_SPECS: dict[str, dict] = {
    "3B": {"kind": "int", "count": 20, "ops": ["×", "÷"], "ranges": [(10, 99), (2, 9)]},
    "5A": {"kind": "decimal", "count": 20, "ops": ["×", "÷"], "ranges": [(1, 99), (2, 9)]},
    "5B": {"kind": "decimal", "count": 20, "ops": ["+", "-"], "ranges": [(1, 99), (1, 99)]},
    "6A": {"kind": "int", "count": 20, "ops": ["×", "÷"], "ranges": [(10, 99), (2, 19)]},
    "6B": {"kind": "int", "count": 20, "ops": ["+", "-", "×"], "ranges": [(100, 999), (2, 9)]},
}


def _fraction(value):
    from fractions import Fraction

    if isinstance(value, Decimal):
        return Fraction(value)
    return Fraction(value)


def _eval_node(node):
    from fractions import Fraction

    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("unsupported constant")
        return Fraction(str(node.value))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_eval_node(node.operand)
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise ValueError("division by zero")
            return left / right
    raise ValueError("unsupported expression")


def safe_calculate(expression: str) -> Decimal | None:
    """Evaluate a pure arithmetic expression with an AST whitelist (never eval)."""
    text = (
        str(expression or "")
        .replace("×", "*")
        .replace("÷", "/")
        .replace("（", "(")
        .replace("）", ")")
        .replace(" ", "")
        .strip()
    )
    if not text or not re.fullmatch(r"[0-9.+\-*/()]+", text):
        return None
    try:
        tree = ast.parse(text, mode="eval")
        value = _eval_node(tree)
    except (SyntaxError, ValueError, ZeroDivisionError):
        return None
    if value.denominator != 1:
        return None
    return Decimal(value.numerator)


_EXPRESSION_RE = re.compile(
    r"(?<![\d.])(\(?\d{1,5}(?:\.\d{1,2})?\)?(?:\s*[+\-×÷]\s*\(?\d{1,5}(?:\.\d{1,2})?\)?){1,3})(?![\d.])"
)


def extract_calculations(text: str, limit: int = 60) -> list[dict]:
    """Extract unique, machine-verifiable arithmetic expressions from PDF text."""
    results: list[dict] = []
    seen: set[str] = set()
    for match in _EXPRESSION_RE.finditer(text or ""):
        raw = re.sub(r"\s+", " ", match.group(1)).strip()
        compact = raw.replace(" ", "")
        if compact in seen:
            continue
        if compact.count("+") + compact.count("-") + compact.count("×") + compact.count("÷") < 1:
            continue
        answer = safe_calculate(raw)
        if answer is None or answer < 0 or answer > 100000:
            continue
        seen.add(compact)
        results.append({"expression": raw, "answer": str(answer.normalize()) if "." in str(answer) else str(int(answer))})
        if len(results) >= limit:
            break
    return results


def _read_pdf_text(path: Path, max_pages: int = 8) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    parts = []
    for page in reader.pages[:max_pages]:
        parts.append(page.extract_text() or "")
    text = "\n".join(parts)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)


def extract_real_calculations(source_dir: Path) -> list[dict]:
    """Return calculation records extracted from the user's real PDFs."""
    root = Path(source_dir)
    records: list[dict] = []
    for spec in CALCULATION_SOURCES:
        path = root / spec["filename"]
        if not path.exists():
            continue
        try:
            text = _read_pdf_text(path)
        except Exception:
            continue
        items = extract_calculations(text, spec["limit"])
        for index, item in enumerate(items, start=1):
            records.append(
                {
                    **item,
                    "grade": spec["grade"],
                    "semester": spec["semester"],
                    "unit_name": spec["unit_name"],
                    "source_path": path,
                    "source_index": index,
                }
            )
    return records


def _format_decimal(value: Decimal) -> str:
    text = format(value.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def generate_original_calculations(key: str) -> list[dict]:
    spec = ORIGINAL_CALCULATION_SPECS.get(key)
    if not spec:
        return []
    rng = random.Random(f"math-{key}")
    results: list[dict] = []
    seen: set[str] = set()
    attempts = 0
    while len(results) < spec["count"] and attempts < spec["count"] * 20:
        attempts += 1
        op = rng.choice(spec["ops"])
        low_a, high_a = spec["ranges"][0]
        low_b, high_b = spec["ranges"][1]
        a = rng.randint(low_a, high_a)
        b = rng.randint(low_b, high_b)
        if spec["kind"] == "decimal":
            a = Decimal(a) / Decimal(10)
            b = Decimal(b) if op == "×" else Decimal(rng.randint(1, 99)) / Decimal(10)
        if op == "×":
            value = Decimal(a) * Decimal(b)
        elif op == "÷":
            if Decimal(b) == 0:
                continue
            value = Decimal(a) / Decimal(b)
            if spec["kind"] == "int":
                if value != value.to_integral_value():
                    continue
            elif value != value.quantize(Decimal("0.01")):
                continue
        elif op == "+":
            value = Decimal(a) + Decimal(b)
        else:
            if Decimal(a) < Decimal(b):
                a, b = b, a
            value = Decimal(a) - Decimal(b)
        if value < 0 or value > 100000:
            continue
        expression = f"{_format_decimal(Decimal(a))} {op} {_format_decimal(Decimal(b))}"
        if expression in seen:
            continue
        seen.add(expression)
        results.append({"expression": expression, "answer": _format_decimal(value)})
    return results
