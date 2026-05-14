import json
import re
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


SESSIONS = {}

YES_RE = re.compile(r"^\s*(да|ага|yes|y|ок|окей|готов|дальше|next)\s*[.!]?\s*$", re.IGNORECASE)
NO_RE = re.compile(r"^\s*(нет|no|n|стоп|хватит|не надо)\s*[.!]?\s*$", re.IGNORECASE)
RESET_RE = re.compile(r"^\s*(сброс|начать заново|restart|reset|start)\s*[.!]?\s*$", re.IGNORECASE)
UNKNOWN_RE = re.compile(r"^\s*(не знаю|сложно сказать|unknown)\s*[.!]?\s*$", re.IGNORECASE)

FALLBACK_BY_INTENT = {
    "fire": "Если ситуация ухудшается — немедленно звоните 101/112 и не рискуйте жизнью.",
    "earthquake": "Оцените обстановку, ожидайте возможные повторные толчки и следуйте указаниям служб.",
    "flood": "Держитесь выше уровня воды, избегайте электричества и следите за официальными предупреждениями.",
    "gas_leak": "Не используйте электричество/огонь, проветрите и срочно звоните 112 или аварийной газовой службе.",
    "medical_emergency": "Если состояние тяжелое — немедленно 103/112. Контролируйте дыхание и сознание до приезда скорой.",
    "heavy_injury": "Если кровотечение усиливается или ухудшается состояние — срочно 103/112. Наблюдайте дыхание/сознание.",
    "road_accident": "Если есть риск пожара или пострадавшие — срочно 112. Держите людей в безопасности вне проезжей части.",
    "poisoning": "Если ухудшается состояние/потеря сознания — срочно 103/112. Сообщите вещество и время контакта.",
    "missing_person": "Если есть риск для жизни — звоните 112. Подготовьте фото и описание, сообщите последние данные.",
    "storm_hurricane": "Держитесь подальше от окон и проводов, при угрозе жизни — 112.",
}

CRITICAL_BY_INTENT = {
    "medical_emergency": [
        "Немедленно вызовите 103 или 112.",
        "Если нет нормального дыхания — начните СЛР: 30 нажатий на грудную клетку / 2 вдоха.",
        "Уложите пострадавшего в устойчивое боковое положение и контролируйте дыхание.",
        "При подозрении на инсульт запомните время начала симптомов и не давайте еду/воду.",
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона.",
    ],
    "heavy_injury": [
        "Вызовите 103 или 112.",
        "Прижмите рану чистой тканью и постарайтесь остановить кровотечение.",
        "При сильном артериальном кровотечении используйте жгут выше раны.",
        "Запишите время наложения жгута.",
        "Не извлекайте предмет из раны, зафиксируйте его повязкой вокруг.",
        "Сохраняйте пострадавшего в тепле и наблюдайте за сознанием/дыханием.",
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона.",
    ],
    "road_accident": [
        "Вызовите 112.",
        "При угрозе пожара отведите людей на безопасное расстояние и не допускайте искр/огня.",
        "Постарайтесь обозначить место аварии и держите людей за пределами проезжей части.",
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона.",
    ],
    "gas_leak": [
        "Позвоните 112 или аварийной газовой службе.",
        "Не включайте и не выключайте электроприборы и свет.",
        "Не зажигайте спички и зажигалки, не используйте открытый огонь.",
        "Перекройте газовый кран, если это безопасно.",
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона.",
    ],
    "fire": [
        "Если есть угроза жизни, немедленно звоните 101 или 112.",
        "Начните эвакуацию по лестнице, не используйте лифт.",
        "При сильном задымлении приоритет: срочная эвакуация, а не тушение очага.",
        "Если путь отрезан, уходите в комнату с окном, герметизируйте щели и сообщите спасателям о местоположении.",
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона.",
    ],
    "flood": [
        "Поднимайтесь на верхние этажи или на возвышенность.",
        "Отключите электричество и газ, если это безопасно (сухие руки, сухой щиток/кран).",
        "Подготовьтесь к немедленной эвакуации и заранее определите безопасный маршрут.",
        "Избегайте движения через затопленные участки.",
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона.",
    ],
    "earthquake": [
        "Во время толчков укройтесь под прочным столом или у несущей стены и защищайте голову.",
        "Не пользуйтесь лифтом до полной стабилизации обстановки.",
        "Не включайте электроприборы и срочно покиньте опасную зону (риск газа/пожара).",
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона.",
    ],
    "poisoning": [
        "Вызовите 103 или 112.",
        "Не вызывайте рвоту без указаний врача.",
        "Сохраните упаковку/название вещества для врачей.",
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона.",
    ],
    "missing_person": [
        "При угрозе жизни — обратитесь в полицию через 112.",
    ],
    "storm_hurricane": [
        "Не подходите к оборванным проводам и упавшим деревьям.",
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона.",
    ],
}

INTENTS = {
    "fire": {
        "pattern": re.compile(r"\b(пожар|огонь|дым|горит|задымлен|гарь|пахнет гарью)\b", re.IGNORECASE),
        "title": "Пожар",
        "base_recommendations": [
            "Если есть угроза жизни, немедленно звоните 101 или 112.",
            "Начните эвакуацию по лестнице, не используйте лифт.",
        ],
        "questions": [
            {"id": "in_building", "type": "yn", "text": "Вы сейчас внутри здания, где пожар/дым? (да/нет)"},
            {"id": "smoke", "type": "yn", "text": "Много дыма и тяжело дышать? (да/нет)"},
            {"id": "small_fire", "type": "yn", "text": "Очаг небольшой и есть огнетушитель под рукой? (да/нет)"},
            {
                "id": "vulnerable_people",
                "type": "yn",
                "text": "Рядом есть дети, пожилые или люди с ограниченной мобильностью? (да/нет)",
            },
        ],
    },
    "earthquake": {
        "pattern": re.compile(r"\b(землетряс|тряск|вибраци)\w*\b", re.IGNORECASE),
        "title": "Землетрясение",
        "base_recommendations": [
            "Отойдите от окон и тяжелых предметов.",
            "Не пользуйтесь лифтом до полной стабилизации обстановки.",
        ],
        "questions": [
            {"id": "inside_building", "type": "yn", "text": "Вы сейчас внутри здания? (да/нет)"},
            {"id": "active_shocks", "type": "yn", "text": "Толчки продолжаются прямо сейчас? (да/нет)"},
            {"id": "injured", "type": "yn", "text": "Есть пострадавшие рядом? (да/нет)"},
            {"id": "gas_smell", "type": "yn", "text": "Есть запах газа или искрение проводки? (да/нет)"},
        ],
    },
    "flood": {
        "pattern": re.compile(r"\b(наводнен|потоп|затопил|вода поднима|подтоплен)\w*\b", re.IGNORECASE),
        "title": "Наводнение",
        "base_recommendations": [
            "Поднимайтесь на верхние этажи или на возвышенность.",
            "Избегайте движения через затопленные участки.",
        ],
        "questions": [
            {"id": "water_level", "type": "yn", "text": "Вода уже зашла в помещение? (да/нет)"},
            {"id": "electricity_on", "type": "ynu", "text": "Электричество в доме еще включено? (да/нет/не знаю)"},
            {"id": "need_evacuation", "type": "yn", "text": "Есть риск, что выход будет отрезан в ближайшее время? (да/нет)"},
            {"id": "supplies", "type": "yn", "text": "Есть запас воды, документов и аптечки минимум на 24 часа? (да/нет)"},
        ],
    },
    "gas_leak": {
        "pattern": re.compile(
            r"(утечка газа|пахнет газом|газовый запах|шипит газ|газовая плита|баллон|\bгаз\b)",
            re.IGNORECASE,
        ),
        "title": "Утечка газа",
        "base_recommendations": [
            "Немедленно откройте окна для проветривания.",
            "Не включайте и не выключайте электроприборы и свет.",
            "Перекройте газовый кран, если это безопасно.",
            "Выведите людей из помещения.",
            "Позвоните 112 или аварийной газовой службе.",
        ],
        "questions": [
            {"id": "smell_strong", "type": "yn", "text": "Запах газа сильный? (да/нет)"},
            {"id": "inside_room", "type": "yn", "text": "Вы сейчас внутри помещения? (да/нет)"},
            {"id": "gas_source", "type": "text", "text": "Газ идет из плиты/баллона/трубы? (если известно)"},
            {"id": "open_fire", "type": "yn", "text": "Есть ли рядом открытый огонь? (да/нет)"},
            {"id": "poison_signs", "type": "yn", "text": "Есть признаки отравления (головокружение, слабость)? (да/нет)"},
        ],
    },
    "medical_emergency": {
        "pattern": re.compile(
            r"(человеку плохо|потерял сознание|без сознания|не дышит|сердце|приступ|инсульт|судорог)",
            re.IGNORECASE,
        ),
        "title": "Медицинская чрезвычайная ситуация",
        "base_recommendations": [
            "Немедленно вызовите 103 или 112.",
            "Проверьте сознание и дыхание.",
            "Уложите человека на ровную поверхность.",
            "Обеспечьте доступ свежего воздуха.",
        ],
        "questions": [
            {"id": "in_consciousness", "type": "yn", "text": "Человек в сознании? (да/нет)"},
            {"id": "breathing_normal", "type": "yn", "text": "Он дышит нормально? (да/нет)"},
            {"id": "heavy_bleeding", "type": "yn", "text": "Есть сильное кровотечение? (да/нет)"},
            {"id": "chest_pain", "type": "yn", "text": "Есть боль в груди? (да/нет)"},
            {"id": "seizures", "type": "yn", "text": "Есть судороги? (да/нет)"},
        ],
    },
    "heavy_injury": {
        "pattern": re.compile(r"(кровь|кровотечени|порез|рана|травма|перелом)", re.IGNORECASE),
        "title": "Сильная травма / кровотечение",
        "base_recommendations": [
            "Вызовите 103 или 112.",
            "Ограничьте движения поврежденной области до осмотра медиками.",
        ],
        "questions": [
            {"id": "strong_bleeding", "type": "yn", "text": "Кровотечение сильное? (да/нет)"},
            {"id": "fainting", "type": "yn", "text": "Есть потеря сознания? (да/нет)"},
            {"id": "wound_location", "type": "text", "text": "Где находится рана? (например: рука/нога/голова/живот)"},
            {"id": "object_in_wound", "type": "yn", "text": "Есть предмет в ране? (да/нет)"},
            {"id": "fracture_signs", "type": "yn", "text": "Есть признаки перелома? (да/нет)"},
        ],
    },
    "road_accident": {
        "pattern": re.compile(r"(авария|дтп|машина столкнулась|сбила машина|столкновени)", re.IGNORECASE),
        "title": "Дорожно-транспортное происшествие (ДТП)",
        "base_recommendations": [
            "Включите аварийную сигнализацию.",
            "Обеспечьте безопасность места аварии (включая знак аварийной остановки).",
            "Вызовите 112.",
        ],
        "questions": [
            {"id": "has_victims", "type": "yn", "text": "Есть пострадавшие? (да/нет)"},
            {"id": "fuel_smoke", "type": "yn", "text": "Есть утечка топлива или дым? (да/нет)"},
            {"id": "cars_count", "type": "text", "text": "Сколько автомобилей участвовало?"},
            {"id": "road_blocked", "type": "yn", "text": "Дорога перекрыта? (да/нет)"},
            {"id": "stuck_in_car", "type": "yn", "text": "Кто-то зажат в машине? (да/нет)"},
        ],
    },
    "poisoning": {
        "pattern": re.compile(r"(отравил|тошнот|рвот|яд|химикат|угарный газ)", re.IGNORECASE),
        "title": "Отравление",
        "base_recommendations": [
            "Уберите пострадавшего от источника вещества.",
            "Обеспечьте доступ свежего воздуха.",
            "Вызовите 103 или 112.",
        ],
        "questions": [
            {"id": "substance_type", "type": "text", "text": "Что именно было проглочено/вдыхалось? (если известно)"},
            {"id": "event_time", "type": "text", "text": "Когда это произошло? (примерно)"},
            {"id": "has_vomit", "type": "yn", "text": "Есть рвота? (да/нет)"},
            {"id": "has_fainting", "type": "yn", "text": "Есть потеря сознания? (да/нет)"},
            {"id": "has_seizures", "type": "yn", "text": "Есть судороги? (да/нет)"},
        ],
    },
    "missing_person": {
        "pattern": re.compile(r"(пропал человек|не выходит на связь|потерялся|ребенок пропал)", re.IGNORECASE),
        "title": "Потеря человека / нет связи",
        "base_recommendations": [
            "Попробуйте связаться с человеком повторно.",
            "Проверьте места, где он может находиться.",
            "Свяжитесь с родственниками или знакомыми.",
            "При угрозе жизни — обратитесь в полицию через 112.",
        ],
        "questions": [
            {"id": "last_contact", "type": "text", "text": "Когда последний раз была связь?"},
            {"id": "last_place", "type": "text", "text": "Где человек находился в последний раз?"},
            {"id": "health_risks", "type": "ynu", "text": "Есть ли у него проблемы со здоровьем? (да/нет/не знаю)"},
            {"id": "has_phone", "type": "ynu", "text": "Есть ли у него телефон? (да/нет/не знаю)"},
            {"id": "age_info", "type": "text", "text": "Возраст человека?"},
        ],
    },
    "storm_hurricane": {
        "pattern": re.compile(r"(ураган|сильный ветер|буря|шторм|гроза)", re.IGNORECASE),
        "title": "Сильная гроза / ураган",
        "base_recommendations": [
            "Оставайтесь в помещении, если это возможно.",
            "Закройте окна и двери.",
            "Уберите/закрепите предметы с балкона.",
        ],
        "questions": [
            {"id": "outside_or_inside", "type": "text", "text": "Вы на улице или в помещении? (например: 'на улице' / 'дома')"},
            {"id": "building_damage", "type": "yn", "text": "Есть повреждения здания? (да/нет)"},
            {"id": "fallen_wires", "type": "yn", "text": "Есть упавшие деревья или провода? (да/нет)"},
            {"id": "power_outage", "type": "yn", "text": "Есть перебои с электричеством? (да/нет)"},
        ],
    },
}


def extract_int(text: str):
    """Extract first integer from text like '3', 'около 4', etc. Returns None if not found."""
    m = re.search(r"\d+", (text or ""))
    return int(m.group()) if m else None


def create_session():
    session_id = str(uuid.uuid4())
    SESSIONS[session_id] = {"intent": None, "depth": 0, "answers": {}, "shown_recommendations": []}
    return session_id, SESSIONS[session_id]


def get_or_create_session(session_id):
    if session_id and session_id in SESSIONS:
        return session_id, SESSIONS[session_id]
    return create_session()


def detect_intent(text):
    for intent_name, cfg in INTENTS.items():
        if cfg["pattern"].search(text):
            return intent_name
    return None


def first_message():
    return (
        "Опишите ситуацию (выберите или напишите своими словами): "
        "пожар, землетрясение, наводнение, утечка газа, медицинская ЧС (человеку плохо/потеря сознания), "
        "травма/кровотечение, ДТП/авария, отравление, пропал человек/нет связи, гроза/ураган.\n"
        "Я сразу дам рекомендации и задам уточняющие вопросы."
    )


def parse_answer(text, qtype="ynu"):
    t = text.strip().lower()

    if qtype in ("yn", "ynu"):
        if YES_RE.search(t):
            return "yes"
        if NO_RE.search(t):
            return "no"
        if qtype == "ynu" and UNKNOWN_RE.search(t):
            return "unknown"
        return "unknown"

    return t


def dynamic_recommendations(intent_name, answers):
    rec = list(INTENTS[intent_name]["base_recommendations"])
    rec.append(
        "При звонке 112 сообщите: адрес, что произошло, сколько людей пострадало, есть ли дети/пожилые, ваш номер телефона."
    )

    if intent_name == "fire":
        if answers.get("smoke") in ("yes", "unknown"):
            rec.append("При дыме двигайтесь пригнувшись и дышите через влажную ткань.")
        if answers.get("in_building") == "yes":
            rec.append(
                "Если путь отрезан, уходите в комнату с окном, герметизируйте щели и сообщите спасателям о местоположении."
            )
        if answers.get("smoke") == "yes":
            rec.append("При сильном задымлении приоритет: срочная эвакуация, а не тушение очага.")
        if answers.get("small_fire") == "yes":
            rec.append("Тушите только при безопасном отходе и если огонь не распространяется.")
        if answers.get("vulnerable_people") == "yes":
            rec.append("Организуйте эвакуацию уязвимых людей в первую очередь и сообщите об этом 112.")

    if intent_name == "earthquake":
        if answers.get("active_shocks") in ("yes", "unknown"):
            rec.append("Во время толчков укройтесь под прочным столом или у несущей стены и защищайте голову.")
        if answers.get("inside_building") == "yes":
            rec.append("Выходите из здания только после окончания основной серии толчков.")
        if answers.get("injured") == "yes":
            rec.append("Окажите первую помощь и вызовите 103/112 при тяжелых травмах.")
        if answers.get("gas_smell") == "yes":
            rec.append("Не включайте электроприборы и срочно покиньте опасную зону (риск газа/пожара).")

    if intent_name == "flood":
        if answers.get("water_level") == "yes":
            rec.append("Переместите документы и лекарства в водонепроницаемый пакет и держите при себе.")
        if answers.get("electricity_on") in ("yes", "unknown"):
            rec.append("Отключите электричество и газ, если это безопасно (сухие руки, сухой щиток/кран).")
        if answers.get("need_evacuation") == "yes":
            rec.append("Подготовьтесь к немедленной эвакуации и заранее определите безопасный маршрут.")
        if answers.get("supplies") == "no":
            rec.append("Соберите тревожный набор: вода, аптечка, документы, фонарь, зарядка телефона.")

    if intent_name == "gas_leak":
        if answers.get("smell_strong") in ("yes", "unknown"):
            rec.append("Не зажигайте спички и зажигалки, не используйте открытый огонь.")
            rec.append("Не включайте вентиляцию или вытяжку.")
        if answers.get("inside_room") == "yes":
            rec.append("Покиньте помещение после проветривания, не задерживайтесь внутри.")
        if answers.get("open_fire") == "yes":
            rec.append("Немедленно погасите открытый огонь, если это безопасно, и покиньте помещение.")
        gas_source = answers.get("gas_source", "")
        if "плита" in gas_source:
            rec.append("Проверьте, закрыты ли конфорки, и перекройте кран подачи газа.")
        if answers.get("poison_signs") == "yes":
            rec.append("При симптомах отравления — срочно на свежий воздух и вызов 103.")

    if intent_name == "medical_emergency":
        if answers.get("in_consciousness") == "no":
            rec.append("Проверьте дыхание: если нет нормального дыхания — начинайте СЛР, если дышит — уложите на бок.")
        if answers.get("in_consciousness") == "no" and answers.get("breathing_normal") == "yes":
            rec.append("Уложите пострадавшего в устойчивое боковое положение и контролируйте дыхание.")
        if answers.get("breathing_normal") == "no":
            rec.append("Если нет нормального дыхания — начните СЛР: 30 нажатий на грудную клетку / 2 вдоха.")
        if answers.get("heavy_bleeding") == "yes":
            rec.append("Прижмите источник кровотечения чистой тканью и сохраняйте давление повязки.")
        if answers.get("chest_pain") == "yes":
            rec.append("Обеспечьте покой, не давайте физическую нагрузку, наблюдайте до приезда скорой.")
        if answers.get("seizures") == "yes":
            rec.append("Во время судорог уберите опасные предметы рядом, не фиксируйте человека силой, не кладите ничего в рот.")
        rec.append("При подозрении на инсульт запомните время начала симптомов и не давайте еду/воду.")

    if intent_name == "heavy_injury":
        if answers.get("strong_bleeding") in ("yes", "unknown"):
            rec.append("Прижмите рану чистой тканью и постарайтесь остановить кровотечение.")
        if answers.get("object_in_wound") == "yes":
            rec.append("Не извлекайте предмет из раны, зафиксируйте его повязкой вокруг.")
        if answers.get("strong_bleeding") == "yes":
            rec.append("При сильном артериальном кровотечении используйте жгут выше раны.")
            rec.append("Запишите время наложения жгута.")
        if answers.get("fracture_signs") == "yes":
            rec.append("Обездвижьте поврежденную область подручной шиной (фиксируйте суставы выше и ниже).")

        loc = (answers.get("wound_location") or "")
        if loc:
            if any(k in loc for k in ["голов", "череп", "лиц", "глаз"]):
                rec.append(
                    "При травме головы: остановите кровотечение давящей повязкой, следите за сознанием, не давайте пить/есть."
                )
            if any(k in loc for k in ["шея"]):
                rec.append(
                    "При ране шеи: не давите на обе стороны сразу, аккуратно прижмите источник кровотечения и срочно 103/112."
                )
            if any(k in loc for k in ["живот", "брюш", "пузо"]):
                rec.append("При ране живота: не вправляйте ткани/органы, накройте чистой тканью и срочно 103/112.")
            if any(k in loc for k in ["груд", "грудь"]):
                rec.append(
                    "При ране грудной клетки: ограничьте движения, при 'свисте' воздуха наложите герметичную повязку (пленка) и срочно 103/112."
                )
            if any(k in loc for k in ["рук", "кист", "плеч", "лок", "палец"]):
                rec.append("При ране руки: приподнимите конечность, наложите давящую повязку, проверьте чувствительность пальцев.")
            if any(k in loc for k in ["ног", "стоп", "бедр", "колен", "голен"]):
                rec.append("При ране ноги: приподнимите конечность, наложите давящую повязку, при сильной крови — жгут и отметьте время.")

        rec.append("Сохраняйте пострадавшего в тепле и наблюдайте за сознанием/дыханием.")

    if intent_name == "road_accident":
        if answers.get("has_victims") == "yes":
            rec.append("Оцените дыхание и сознание пострадавших, при необходимости оказывайте первую помощь.")
        if answers.get("fuel_smoke") == "yes":
            rec.append("При угрозе пожара отведите людей на безопасное расстояние и не допускайте искр/огня.")
        if answers.get("stuck_in_car") == "yes":
            rec.append("Не извлекайте зажатых людей без угрозы жизни, ожидайте спасателей.")

        n = extract_int(answers.get("cars_count", ""))
        if n is not None:
            if n >= 3:
                rec.append("Массовое ДТП: держите людей подальше от проезжей части, обозначьте место аварии и ожидайте службы.")
                rec.append("Сообщите 112 количество машин и примерное число людей/пострадавших.")
            elif n == 2:
                rec.append(
                    "ДТП с двумя авто: зафиксируйте обстановку (фото/видео) и переместите машины в безопасное место, если нет пострадавших и это разрешено."
                )
            elif n == 1:
                rec.append(
                    "Если это одиночное ДТП — оцените риск повторного столкновения (поворот, обочина) и выставьте знак аварийной остановки."
                )

        rec.append("Постарайтесь обозначить место аварии и держите людей за пределами проезжей части.")

    if intent_name == "poisoning":
        rec.append("Не вызывайте рвоту без указаний врача.")
        rec.append("Сохраните упаковку/название вещества для врачей.")
        if answers.get("has_fainting") == "no":
            rec.append("Дайте пить воду только если человек в сознании и может глотать.")
        if answers.get("has_seizures") == "yes":
            rec.append("При судорогах срочно вызывайте 103 и обеспечьте безопасное пространство вокруг человека.")

    if intent_name == "missing_person":
        rec.append("Подготовьте описание человека (рост, одежда, особые приметы) и актуальное фото.")
        rec.append("Составьте список мест/маршрутов и людей, с кем он мог связаться.")

        hr = answers.get("health_risks")
        if hr in ("yes", "unknown"):
            rec.append("Если есть заболевания/риск дезориентации — сообщите это полиции и действуйте без промедления.")
        if hr == "yes":
            rec.append("Из-за возможных рисков здоровью обращайтесь в полицию немедленно через 112.")

        hp = answers.get("has_phone")
        if hp == "yes":
            rec.append("Попробуйте звонить/писать, попросите человека ответить и отправить геолокацию.")
            rec.append("Сообщите полиции номер телефона — они могут запросить данные у оператора в рамках проверки.")
        elif hp == "no":
            rec.append("Если телефона нет — опросите знакомых/соседей и места, где человек мог появиться, и обращайтесь через 112 при рисках.")

        age = extract_int(answers.get("age_info", ""))
        if age is not None:
            if age <= 12:
                rec.append("Если пропал ребенок — обращайтесь в полицию немедленно через 112, не ждите.")
                rec.append("Организуйте быстрый поиск рядом: двор/подъезд/магазины, опросите свидетелей.")
            elif age <= 17:
                rec.append("Если пропал подросток — начните поиск сразу и при отсутствии связи обращайтесь через 112.")
            elif age >= 65:
                rec.append("Если пропал пожилой человек — высокий риск для здоровья: обращайтесь в 112 без промедления.")
                rec.append("Проверьте больницы/травмпункты, если есть основания (падение, дезориентация).")

        lc = answers.get("last_contact", "")
        if lc:
            if any(k in lc for k in ["сут", "день", "вчера", "позавчера"]):
                rec.append("Если связи нет уже сутки и более — повышайте срочность: обращайтесь через 112 и расширяйте круг поиска.")
            if any(k in lc for k in ["час", "часа", "часов", "минут"]):
                rec.append("Если связи нет несколько часов — проверьте ближайшие места и контакты, при рисках — звоните 112.")

        lp = answers.get("last_place", "")
        if lp:
            if any(k in lp for k in ["лес", "парк", "горы", "тропа"]):
                rec.append("Если пропал в лесу/парке — срочно 112, сообщите ориентиры, последний маршрут и что было на нем надето.")
                rec.append("Не откладывайте: в природной среде риск переохлаждения/травм выше.")
            if any(k in lp for k in ["река", "озер", "море", "вода", "пляж"]):
                rec.append("Если последнее место рядом с водой — срочно 112 (риск утопления).")
            if any(k in lp for k in ["метро", "вокзал", "станц", "автобус", "трамвай"]):
                rec.append("Если пропал в транспорте/на вокзале — обратитесь к охране/дежурным, попросите проверить камеры и объявления.")

    if intent_name == "storm_hurricane":
        rec.append("Держитесь подальше от окон и стекла.")
        rec.append("Не подходите к оборванным проводам и упавшим деревьям.")
        if "улиц" in answers.get("outside_or_inside", ""):
            rec.append("Найдите ближайшее капитальное укрытие, избегайте деревьев и рекламных конструкций.")
        if answers.get("power_outage") == "yes":
            rec.append("Отключите чувствительную технику от сети и используйте фонари вместо свечей.")

    rec = list(dict.fromkeys(rec))
    return rec


def pick_recommendations(intent_name, answers, shown_recommendations, limit=3):
    """
    1) Try to show new recommendations not shown before
    2) If none, show critical recommendations (can repeat)
    3) Else show per-intent fallback
    """
    all_recs = dynamic_recommendations(intent_name, answers)

    new_recs = [r for r in all_recs if r not in shown_recommendations]
    if new_recs:
        return new_recs[:limit]

    critical = CRITICAL_BY_INTENT.get(intent_name, [])

    relevant_critical = []
    if intent_name == "medical_emergency":
        if answers.get("breathing_normal") == "no":
            relevant_critical.append("Если нет нормального дыхания — начните СЛР: 30 нажатий на грудную клетку / 2 вдоха.")
        if answers.get("in_consciousness") == "no" and answers.get("breathing_normal") == "yes":
            relevant_critical.append("Уложите пострадавшего в устойчивое боковое положение и контролируйте дыхание.")
        if answers.get("in_consciousness") == "no":
            relevant_critical.append("Немедленно вызовите 103 или 112.")
        if answers.get("chest_pain") == "yes":
            relevant_critical.append("Немедленно вызовите 103 или 112.")
    elif intent_name == "heavy_injury":
        if answers.get("strong_bleeding") in ("yes", "unknown"):
            relevant_critical.append("Прижмите рану чистой тканью и постарайтесь остановить кровотечение.")
        if answers.get("strong_bleeding") == "yes":
            relevant_critical.append("При сильном артериальном кровотечении используйте жгут выше раны.")
            relevant_critical.append("Запишите время наложения жгута.")
        if answers.get("object_in_wound") == "yes":
            relevant_critical.append("Не извлекайте предмет из раны, зафиксируйте его повязкой вокруг.")
        if answers.get("fainting") == "yes":
            relevant_critical.append("Вызовите 103 или 112.")
    else:
        relevant_critical = list(critical)

    relevant_critical = [r for r in relevant_critical if r in all_recs or r in critical]
    relevant_critical = list(dict.fromkeys(relevant_critical))

    if relevant_critical:
        return relevant_critical[:limit]

    fallback = FALLBACK_BY_INTENT.get(intent_name, "Сохраняйте спокойствие и при угрозе жизни звоните 112.")
    return [fallback]


def format_turn_response(intent_name, depth, recommendations):
    cfg = INTENTS[intent_name]
    question = cfg["questions"][depth]["text"]
    rec_text = "\n".join([f"- {item}" for item in recommendations])
    return (
        f"Сценарий: {cfg['title']}\n"
        f"Рекомендации сейчас:\n{rec_text}\n"
        f"Уточнение {depth + 1}/{len(cfg['questions'])}: {question}"
    )


def finish_consultation(intent_name, answers):
    title = INTENTS[intent_name]["title"]
    recommendations = dynamic_recommendations(intent_name, answers)
    rec_text = "\n".join([f"- {item}" for item in recommendations[:8]])
    return (
        f"Итог по сценарию '{title}':\n"
        f"{rec_text}\n"
        "Если обстановка ухудшается, сразу звоните 112. "
        "Для новой консультации напишите 'сброс' и опишите другую ситуацию."
    )


def handle_message(session, text):
    text = text.strip()
    if not text:
        return "Введите описание ситуации или команду: 'сброс'."

    if RESET_RE.search(text):
        session["intent"] = None
        session["depth"] = 0
        session["answers"] = {}
        session["shown_recommendations"] = []
        return "Диалог сброшен. " + first_message()

    if session["intent"] is None:
        intent_name = detect_intent(text)
        if not intent_name:
            return (
                "Не распознал тип ЧС. Попробуйте: пожар, землетрясение, наводнение, "
                "утечка газа, человеку плохо, травма, ДТП, отравление, пропал человек, ураган."
            )

        session["intent"] = intent_name
        session["depth"] = 0
        session["answers"] = {}
        session["shown_recommendations"] = []

        recommendations = pick_recommendations(intent_name, session["answers"], session["shown_recommendations"])
        session["shown_recommendations"].extend(recommendations)

        return format_turn_response(intent_name=intent_name, depth=0, recommendations=recommendations)

    intent_name = session["intent"]
    cfg = INTENTS[intent_name]
    depth = session["depth"]

    if depth >= len(cfg["questions"]):
        final_message = finish_consultation(intent_name, session["answers"])
        session["intent"] = None
        session["depth"] = 0
        session["answers"] = {}
        session["shown_recommendations"] = []
        return final_message

    q = cfg["questions"][depth]
    qtype = q.get("type", "ynu")
    ans = parse_answer(text, qtype=qtype)

    if qtype in ("yn", "ynu") and ans == "unknown":
        allowed = "Пожалуйста, ответьте 'да' или 'нет'." if qtype == "yn" else "Пожалуйста, ответьте 'да', 'нет' или 'не знаю'."
        return f"{allowed}\nВопрос: {q['text']}"

    session["answers"][q["id"]] = ans
    session["depth"] += 1

    if session["depth"] >= len(cfg["questions"]):
        final_message = finish_consultation(intent_name, session["answers"])
        session["intent"] = None
        session["depth"] = 0
        session["answers"] = {}
        session["shown_recommendations"] = []
        return final_message

    recommendations = pick_recommendations(intent_name, session["answers"], session["shown_recommendations"])
    session["shown_recommendations"].extend(recommendations)

    return format_turn_response(intent_name=intent_name, depth=session["depth"], recommendations=recommendations)


class ChatHandler(BaseHTTPRequestHandler):
    def _json_response(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._json_response({}, status=204)

    def do_POST(self):
        if self.path != "/api/chat":
            self._json_response({"error": "Not found"}, status=404)
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(content_length) if content_length > 0 else b"{}"
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, json.JSONDecodeError):
            self._json_response({"error": "Invalid JSON"}, status=400)
            return

        message = str(data.get("message", ""))
        session_id = data.get("session_id")
        session_id, session = get_or_create_session(session_id)

        if message.strip():
            reply = handle_message(session, message)
        else:
            reply = first_message()

        self._json_response({"session_id": session_id, "reply": reply})

    def log_message(self, format, *args):
        return


def run_server(host="127.0.0.1", port=8000):
    server = ThreadingHTTPServer((host, port), ChatHandler)
    print(f"Emergency bot API started on http://{host}:{port}")
    print("Endpoint: POST /api/chat")
    server.serve_forever()


if __name__ == "__main__":
    run_server()