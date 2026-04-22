"""
Diverse, personalized message templates to prevent WhatsApp template-ban detection.
Each variant uses different angles, personalization depth, and sentence structure.
"""

TEMPLATES = {
    "generic": {
        "en": [
            # Variant 1: Direct approach
            "Hi {contact_name}, I checked out {name}.\n\nYou do good work, but your online presence could bring you more {goal} with a cleaner layout and a stronger call to action.\n\nI build fast, professional websites for local businesses in 5-7 days.\n\nI noticed 2-3 things you could improve right away. Want me to send them here?",
            # Variant 2: Observation-first
            "Hey {contact_name}, I was impressed by what {name} does.\n\nThing is, your website doesn't quite match the quality of your actual work. A lot of potential {goal} are probably bouncing because of a weak first impression.\n\nI help businesses like yours redesign their sites in about a week.\n\nInterested in hearing 3 quick ideas?",
            # Variant 3: Problem-focused
            "Hi {contact_name}, saw {name} online and I think you're leaving money on the table.\n\nYour current website isn't working as hard as it could. Better design + stronger messaging = way more {goal}.\n\nI specialize in fast, affordable site redesigns for local businesses.\n\nWant a quick breakdown of what I'd change?",
            # Variant 4: Curiosity angle
            "Hey {contact_name}, quick question about {name} — do you track how many people bounce off your website?\n\nMost businesses don't, but it's usually the #1 reason they're not getting enough {goal}.\n\nI build websites that actually convert. Takes me 5-7 days.\n\nWanna see what a better version could look like?",
            # Variant 5: Compliment + opportunity
            "{contact_name}, I like the vibe of {name}. But I think you could reach way more {goal} if your online presence matched the quality of what you offer.\n\nI've done this for dozens of local businesses — usually takes a week.\n\nIf you're open to ideas, I can send you 3 specific improvements.",
        ],
        "sq": [
            # Variant 1: Direct
            "Përshëndetje! E pashë {name} dhe më la përshtypje puna juaj.\n\nMendoj që me një prezencë më profesionale online mund të merrni më shumë {goal}.\n\nUnë krijoj faqe interneti për biznese lokale brenda 5-7 ditësh.\n\nVura re 2-3 gjëra që mund t'i përmirësoni menjëherë. Dëshironi t'jua dërgoj këtu?",
            # Variant 2: Observation angle
            "Tungjatjeta! Sapo hasa në {name} dhe duket si biznes serioz.\n\nProblem: faqja juaj online nuk e tregon këtë. Shumë potencialë {goal} po largohen sepse nuk dukeni serioz në web.\n\nUne bëj website të shpejta për biznese si juaji.\n\nA doni të dërgoj 3 ide konkrete?",
            # Variant 3: Gap identification
            "Mirëdita {contact_name}! Pashë {name} dhe vura re disa gjëra...\n\nBiznesi juaj duket i rregullt, por faqja aktuale po ju ndalon të merrni më shumë {goal}.\n\nNje faqe më e mirë + teksti më i fortë = shumë më shumë enquiries.\n\nDo t'ju dërgoj sugjerime nëse interesoheni?",
            # Variant 4: Trust-building
            "Hey {contact_name}, pyetje shpejta — sa persona e prekin faqen e {name} dhe largohen pa kontaktuar ju?\n\nShumica nuk e dine, por ky është arsyeja #1 përse nuk marrin {goal}.\n\nKrijoj faqe që punojnë vërtet. Gati në 5-7 ditë.\n\nDo t'ju bente mirë të dërgoj disa ide?",
            # Variant 5: Compliment path
            "Përshëndetje! {name} duket i jashtëzakonshëm, por mendoj që faqja juaj po humbur shumë {goal}.\n\nMe një website më të mirë, ju do të arrini shumë më shumë njerëz.\n\nKam këtë përvojë — zakonisht punë që në një javë.\n\nDo të doni të shohni 3 ide konkrete?",
            # Variant 6: Timeline urgency
            "Tungjatjeta {contact_name}! Sapo pashë {name} dhe mendova — sa kohë po e bëni pa një website të duhur?\n\nÇdo ditë që e çoni pa përmirësim, humbisni {goal}.\n\nUnë mund ta zgjidh këtë në një javë.\n\nA doni të diskutojmë?",
            # Variant 7: Comparative angle
            "Hi! Pashë {name} — duhet të thom, konkurrenti juaj kanë faqe shumë më të mira.\n\nMendoj se ju mund të kaloni të gjithë nëse ndryshim strategjinë tuaj online.\n\nZgjedh I bëj këtë për biznese lokale brenda 5-7 ditësh.\n\nInteresoheni?",
            # Variant 8: Specific weakness
            "Përshëndetje! Pyetja për {name} — përse faqja juaj nuk ka 'Call to Action' të qartë?\n\nMendoj që shumica e vizitorëve nuk i dinë se çka të bëjnë pas.\n\nKjo është çudi shumë lehtë për ta rregulluar — dhe do të ndryshoje shumë.\n\nDo t'ju dërgoj ide?",
        ]
    },
    "no_website": {
        "en": [
            # Variant 1: Direct gap
            "Hi {contact_name}, I came across {name} and noticed you do not have a proper website yet.\n\nA lot of local customers search online before they call or visit. I build simple, professional websites for local businesses that help them look credible and get more inquiries.\n\nIf you want, I can send you a quick idea for what your website could look like.",
            # Variant 2: Opportunity cost
            "Hey {contact_name}, I was looking at {name} online and realized — you don't have a website.\n\nThat's probably costing you more {goal} than you realize. Most people Google first, then call.\n\nI help businesses like yours get live in about a week, usually for a reasonable budget.\n\nWant a quick sketch of what we could build?",
            # Variant 3: Competitive disadvantage
            "{contact_name}, I noticed {name} isn't on the web yet. Your competitors are.\n\nEvery day without a website is another potential customer going to them instead of you.\n\nI specialize in getting local businesses online fast — usually 5-7 days.\n\nShould we talk about it?",
            # Variant 4: Social proof angle
            "Hi {contact_name}, quick observation: I was searching for businesses like {name} on Google and noticed you're not showing up.\n\nThat's the whole game now — if you're not findable online, potential {goal} go to whoever is.\n\nLet me send you a quick idea for getting you up to speed.",
            # Variant 5: Fear of missing out
            "Hey {contact_name}, this might be forward, but {name} is missing out by not having a website.\n\nI see it all the time — local businesses suddenly get 20-30% more {goal} just by being findable online.\n\nIt doesn't have to be fancy. Simple works.\n\nInterested?",
        ],
        "sq": [
            # Variant 1: Direct
            "Përshëndetje! E pashë {name} dhe vura re që ende nuk keni një website profesional.\n\nShumë klientë kërkojnë online para se të telefonojnë ose të vizitojnë biznesin. Një faqe e thjeshtë dhe profesionale ju ndihmon të dukeni më serioz dhe të merrni më shumë kërkesa.\n\nNëse dëshironi, mund t'ju dërgoj një ide të shpejtë se si mund të duket faqja juaj.",
            # Variant 2: Missing revenue angle
            "Tungjatjeta! Sapo gjeta {name} online — biznes me potencial të madh, por pa website akoma.\n\nNë ditët e sotme, klientët kërkojnë Google para se të telefonojnë. Pa një faqe, ju humbisni prej tyre pa e ditur.\n\nUnë krijoj faqe të thjeshta dhe profesionale për biznese lokale brenda 5-7 ditësh.\n\nMund t'ju dërgoj një ide konkrete nëse dëshironi.",
            # Variant 3: Credibility gap
            "Mirëdita! Kam parë {name} dhe m'u duk çudi që nuk keni ende faqe zyrtare.\n\nKjo është pikërisht ajo që po ju ndalon të merrni më shumë klientë nga Google. Një faqe e mirë e bën biznesin tuaj të duket serioz që në sekondën e parë.\n\nPo krijoj website për biznese në Kosovë — shpejt dhe pa ndërlikime.\n\nJa një ide? Mund t'jua dërgoj pa obligim.",
            # Variant 4: Search visibility
            "Përshëndetje! Po shikoja {name} dhe vura re që pa një website po humbisni klientë që mund t'ju gjenin lehtë.\n\nShumica e njerëzve sot kërkojnë në Google para se të telefonojnë — pa faqe, ju nuk dukeni fare.\n\nNdërtoj faqe profesionale për biznese lokale, gati për 5-7 ditë.\n\nA doni të hidhni një sy në një ide të përshtatur për ju?",
            # Variant 5: Time sensitivity
            "Tungjatjeta! Më pëlqeu {name} por pashë që nuk keni një faqe zyrtare ende.\n\nSot klientët nuk telefonojnë direkt — ata kërkojnë së pari në Google. Pa website, biznesi juaj nuk del fare.\n\nUnë bëj faqe të thjeshta, të shpejta dhe të lira për biznese si juaji.\n\nNëse doni, mund t'ju dërgoj një ide pa obligim — vetëm të shihni.",
            # Variant 6: Specific loss
            "Hey {contact_name}, këto javë sa të tjera po prisni për website?\n\nÇdo 10 persona që kërkojnë {name} në Google dhe nuk gjejnë, janë {goal} të humbur.\n\nMund ta rregulluajmë këtë në një javë.\n\nDo të interesoheni?",
        ]
    },
    "outdated_website": {
        "en": [
            # Variant 1: Direct assessment
            "Hi {contact_name}, I checked the website for {name}.\n\nYour business looks solid, but the website feels outdated and may be costing you trust and leads.\n\nI help local businesses redesign their sites into something modern, mobile-friendly, and focused on getting more {goal}.\n\nIf you want, I can send you 3 specific improvements I would make.",
            # Variant 2: First impression
            "{contact_name}, I visited {name}'s website. Here's the thing — when someone visits, they form an opinion in seconds. Right now, that opinion is probably 'outdated'.\n\nA fresh redesign could change that and bring you more {goal}.\n\nI specialize in this. Takes about a week.\n\nWant to hear my thoughts?",
            # Variant 3: Mobile focus
            "Hey {contact_name}, I took a look at {name} on mobile — which is where most people visit.\n\nNot great. The design is outdated, the layout is confusing, and I bet your {goal} rate is suffering.\n\nLet me send you a few ideas on how we could fix this fast.",
            # Variant 4: Competitive reframe
            "Hi {contact_name}, your website for {name} probably served you well a few years ago.\n\nBut today? It's holding you back compared to competitors with modern sites.\n\nI've redesigned dozens of sites exactly like this. Huge impact.\n\nWant a quick breakdown?",
        ],
        "sq": [
            # Variant 1: Direct
            "Përshëndetje! E kontrollova faqen e {name}.\n\nBiznesi juaj duket serioz, por faqja aktuale mund të jetë duke ju humbur besim dhe klientë potencialë.\n\nUnë ridizajnoj faqe për biznese lokale në diçka moderne, të pastër dhe të optimizuar për telefon.\n\nNëse dëshironi, mund t'ju dërgoj 3 përmirësime konkrete që do t'i bëja.",
            # Variant 2: First impression angle
            "Hey {contact_name}, pashë faqen e {name} — dhe e para përshtypje nuk ishte e mirë.\n\nFaqja duket e vjetër, njerëzit hapet të largohen në sekonda. Ky është gjë e thjeshtë për ta ndryshuar.\n\nNje redesign modern mund t'ju sjellë shumë më shumë {goal}.\n\nDo t'ju dërgoj ide konkrete?",
            # Variant 3: Mobile-specific
            "Mirëdita! Hipa në faqen e {name} përmes telefonit — dhe sinqerisht, nuk duket mirë.\n\nDizajni i vjetër, layout konfuz, njerëzit largohen menjëherë.\n\nMund ta rregulloj këtë në një javë.\n\nA ju intereson të dërgoj disa ide?",
            # Variant 4: Timeline framing
            "Përshëndetje! Website-i i {name} ndoshta ishte i mirë para 3-4 viteve.\n\nSot? Po ju pengon krahasuar me konkurrenten me site-e moderne.\n\nKam bërë këtë dhjetëra herë — rezultatet janë të mira.\n\nA doni të shohim se çka mund ta bëjmë?",
        ]
    },
    "booking": {
        "en": [
            # Variant 1: Direct
            "Hi {contact_name}, I came across {name}.\n\nYou look like the kind of business that would benefit from a website built around bookings, not just information.\n\nI design websites for local businesses that make it easier for customers to find you, trust you, and book faster.\n\nWant me to send a quick idea tailored to your business?",
            # Variant 2: Problem framing
            "{contact_name}, I was thinking about {name} — and I realized most of your {goal} are probably still calling or emailing to book.\n\nWhat if they could book online instead? 24/7?\n\nI build booking websites for service businesses. Huge time-saver.\n\nShould we talk about it?",
            # Variant 3: Competitive advantage
            "Hey {contact_name}, businesses like {name} that have online booking are crushing it right now.\n\nNo phone tag, no back-and-forth — customers book directly, and they're happy.\n\nLet me show you what that could look like for your business.",
        ],
        "sq": [
            # Variant 1: Direct
            "Përshëndetje! E pashë {name}.\n\nDuket si biznes që do të përfitonte shumë nga një website i ndërtuar për rezervime, jo vetëm për informacion.\n\nUnë krijoj faqe që i ndihmojnë klientët t'ju gjejnë më lehtë, t'ju besojnë më shpejt dhe të rezervojnë pa humbur kohë.\n\nDëshironi t'ju dërgoj një ide të shpejtë të përshtatur për biznesin tuaj?",
            # Variant 2: Problem angle
            "Tungjatjeta! Po mendoja për {name} — dhe vura re që zakonisht {goal} po telefonojnë për të rezervuar.\n\nPo sikur të mund ta bënin këtë online? 24/7?\n\nKrijoj website me sistem rezervimesh. Kurse shumë kohë.\n\nA doni ta diskutojmë?",
            # Variant 3: Social proof
            "Mirëdita {contact_name}! Bizneseve si {name} që kanë booking online po u shkon shumë mirë.\n\nNuk ka më telefonata të panevojshme — klientët rezervojnë direkt.\n\nMund t'ju dërgoj një shembull të çka mund të duket për ju.",
        ]
    },
    "followup_1": {
        "en": [
            "Hi {contact_name}, just following up on my last message about {name}.\n\nI had a few ideas for how you could improve your online presence and get more {goal}.\n\nIf you want, I can send them in one short message. No pressure.",
            "Hey {contact_name}, didn't hear back on my last note about {name}.\n\nMaybe you're busy — totally get it. But if you're interested, I've got 3 quick ideas that could help.\n\nLet me know!",
        ],
        "sq": [
            "Përshëndetje! Po ju shkruaj shkurt si vazhdim i mesazhit tim të fundit për {name}.\n\nKam disa ide të thjeshta se si mund ta përmirësoni prezencën online dhe të merrni më shumë {goal}.\n\nNëse dëshironi, mund t'jua dërgoj në një mesazh të shkurtër. Pa obligim.",
            "Hey {contact_name}, nuk kam dëgju përgjigje në mesazhin tim të fundit për {name}.\n\nNdoshta je i zënë — e kupton. Por nëse të intereson, kam 3 ide të shpejta që mund të ndihmojnë.\n\nThem!",
        ]
    },
    "followup_2": {
        "en": [
            "Hi {contact_name}, one last message from me about {name}.\n\nI help local businesses get a professional website live in 5-7 days, and I think you would be a strong fit.\n\nIf now is not the right time, no problem. If you want, I can still send you a few free suggestions you can use anytime.",
            "Hey {contact_name}, last follow-up.\n\nJust wanted to say — if you ever decide it's time to upgrade {name}'s online presence, I'm here.\n\nNo pressure, but the offer stands. Let me know if you want those ideas.",
        ],
        "sq": [
            "Përshëndetje! Edhe një mesazh i fundit nga ana ime për {name}.\n\nUnë ndihmoj bizneset lokale të dalin online me një website profesional në 5-7 ditë dhe mendoj se do t'ju përshtatej mirë.\n\nNëse tani nuk është momenti i duhur, nuk ka problem. Nëse dëshironi, mund t'ju dërgoj disa sugjerime falas që mund t'i përdorni kur të doni.",
            "Hey {contact_name}, follow-up i fundit.\n\nSimplement doja të thom — nëse ndonjëherë vendosësh të përmirësosh prezencën online të {name}, jam këtu.\n\nPa presion, por propozimi qëndron. Më thua nëse të doni ato ide.",
        ]
    },
    "reply_positive": {
        "en": [
            "Perfect.\n\nI took a quick look and here are 3 improvements I would suggest for {name}:\n1. Stronger headline and call to action\n2. Cleaner mobile layout\n3. Better structure for trust and inquiries\n\nIf you want, I can send you the package I would recommend for your business.",
            "Great to hear from you! Here's what I noticed about {name}:\n\n1. The headline doesn't grab attention (it should highlight the main benefit)\n2. On mobile, the layout feels cramped — visitors bounce\n3. You're missing a clear next step (what should someone do after reading?)\n\nLet me know if you want to fix these. I can have a redesign ready in a week.",
        ],
        "sq": [
            "Perfekt.\n\nI hodha një sy të shpejtë dhe këto janë 3 përmirësime që do t'i sugjeroja për {name}:\n1. Titull dhe thirrje më e fortë për veprim\n2. Pamje më e pastër në telefon\n3. Strukturë më e mirë për besim dhe kërkesa\n\nNëse dëshironi, mund t'ju dërgoj paketën që do t'ju rekomandoja për biznesin tuaj.",
            "Super të të nge përgjigje! Këto janë 3 gjëra që vura re në {name}:\n\n1. Titulli nuk tërheq vëmendjen (duhet të tregojë përfitimin kryesor)\n2. Në telefon, layout-i duket i ngjesht — vizitorët largohen\n3. Po të mungon një qartë next step (çka duhet bërë vizitori pas leximit?)\n\nMë thua nëse dëshiron t'i rregulluajmë. Mund të ketë redesign gati në një javë.",
        ]
    }
}

def get_random_template(template_name: str, language: str) -> str:
    """Get a random variant from a template."""
    import random
    pool = TEMPLATES.get(template_name, TEMPLATES["generic"]).get(
        language, TEMPLATES["generic"]["sq"]
    )
    variants = pool if isinstance(pool, list) else [pool]
    return random.choice(variants)
