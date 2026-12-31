"""Tests for voice_timing.py: when a sentence asks for it, on made-up homes. The lines are as in test_voice_rules.py; after "@" is
when: a time (one with "?" can be 12 hours later), until when, how long, the days, whether it is once."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import homes  # noqa: E402
import voice as V  # noqa: E402


class Hebrew(V.Sentences):
    def test_a_time_and_how_long(self):
        self.check(homes.big(), """
            כל יום בשש תדליק את הדוד לשעה = part: on heater @ 06:00? 60min daily
            > בערב = yes: on heater @ 18:00 60min daily
            > כן = save
            תדליק את הדוד כל יום בשש בערב לשעה = yes: on heater @ 18:00 60min daily
            תדליק את הדוד בשעה 18:00 לשעה וחצי = yes: on heater @ 18:00 90min
            תדליק את הדוד מחר בבוקר = hour: on heater @ +1d morning
            > בשש = yes: on heater @ 06:00 +1d
            תדליק את הדוד מחר בשש בבוקר לחצי שעה = yes: on heater @ 06:00 30min +1d
            תדליק את הדוד בעוד שעה = yes: on heater @ wait+60
            תדליק את הדוד בעוד שעה לחצי שעה = yes: on heater @ wait+60 30min
            תדליק את הדוד עוד עשר דקות = yes: on heater @ wait+10
            תכבה את הדוד בעוד חצי שעה = yes: off heater @ wait+30
            תכבה את המזגן במרתף בעוד שעתיים = yes: off cellar_ac @ wait+120
            תכבה את המזגן במרתף ב-23 = yes: off cellar_ac @ 23:00
            תכבה את המזגן במרתף ב-23:00 = yes: off cellar_ac @ 23:00
            תכבה את המזגן במרתף באחת עשרה בלילה = yes: off cellar_ac @ 23:00
            תכבה את המזגן במרתף בחצות = yes: off cellar_ac @ 00:00
            תדליק את המזגן במרתף ב-23 = say unclear [23]
            תדליק את המזגן במרתף ב-23:00 על 24 = yes: on cellar_ac 24 @ 23:00
            תדליק את המזגן במרתף ב-7 בערב על 24 מעלות = yes: on cellar_ac 24 @ 19:00
            תדליק את המזגן במרתף על 24 בשבע וחצי בערב = yes: on cellar_ac 24 @ 19:30""")

    def test_from_and_until(self):
        self.check(homes.big(), """
            תדליק את האור במרתף בשקיעה = yes: on cellar_lamp @ sunset
            תדליק את האור במרתף חצי שעה לפני השקיעה = yes: on cellar_lamp @ sunset-30
            תדליק את האור במרתף עשר דקות אחרי השקיעה עד 23:00 = yes: on cellar_lamp @ sunset+10 -23:00
            תדליק את האור במרתף כל ערב בשבע עד אחת עשרה = yes: on cellar_lamp @ 19:00 -23:00 daily
            תדליק את האור במרתף מ-6 עד 8 בערב = yes: on cellar_lamp @ 18:00 -20:00
            תדליק את האור במרתף מהשקיעה עד חצות = yes: on cellar_lamp @ sunset -00:00
            תדליק את האור במרתף בין שש לשמונה בערב = yes: on cellar_lamp @ 18:00 -20:00
            תדליק את האור במרתף בשש בערב ותכבה בשמונה = yes: on cellar_lamp @ 18:00 -20:00
            תדליק את האור במרתף בשש בערב ותכבה אותו אחרי שעה = yes: on cellar_lamp @ 18:00 60min
            תדליק את האור במרתף ב-18:00-20:00 = yes: on cellar_lamp @ 18:00 -20:00
            תדליק את האור במרתף עד 23:00 = say until
            תדליק את האור במרתף בערב = hour: on cellar_lamp @ evening
            > בשמונה = yes: on cellar_lamp @ 20:00
            תדליק את האור במרתף הערב = hour: on cellar_lamp @ +0d evening
            תדליק את האור במרתף הלילה באחת = yes: on cellar_lamp @ 01:00 +0d""")

    def test_which_days(self):
        self.check(homes.big(), """
            תדליק את הדוד ביום שישי בשלוש אחר הצהריים לשעה = often: on heater @ 15:00 60min fri
            > כל שבוע = yes: on heater @ 15:00 60min fri
            תדליק את הדוד בימי ראשון ושלישי ב-06:30 = yes: on heater @ 06:30 sun,tue
            תדליק את הדוד בימים א-ה ב-06:30 = yes: on heater @ 06:30 sun,mon,tue,wed,thu
            תדליק את הדוד בימים א' ב' וג' בשש בבוקר = yes: on heater @ 06:00 sun,mon,tue
            תדליק את הדוד מראשון עד חמישי בשש בבוקר = yes: on heater @ 06:00 sun,mon,tue,wed,thu
            תדליק את הדוד כל יום חוץ משבת בשש בבוקר = yes: on heater @ 06:00 sun,mon,tue,wed,thu,fri
            תדליק את הדוד כל יום חוץ משבת וחג בשש בבוקר = yes: on heater @ 06:00 daily not_holy
            תדליק את הדוד כל יום חוץ משישי ושבת בשש בבוקר = yes: on heater @ 06:00 sun,mon,tue,wed,thu
            תדליק את הדוד בימי חול ב-6:30 בבוקר = yes: on heater @ 06:30 daily not_holy
            תדליק את הדוד בערב שבת בשעה 15:00 לשעתיים = often: on heater @ 15:00 120min shabbat_eve
            > כל שבוע = yes: on heater @ 15:00 120min shabbat_eve
            תדליק את הדוד בכל ערב שבת בשעה 15:00 לשעתיים = yes: on heater @ 15:00 120min shabbat_eve
            תדליק את הדוד בשבת ב-20:00 = often: on heater @ 20:00 shabbat
            > רק הפעם = yes: on heater @ 20:00 shabbat once
            תדליק את האור במרתף בערבי חג בשקיעה = yes: on cellar_lamp @ sunset holiday_eve
            תדליק את הדוד בשני ב-20:00 = say not_understood [בשני]
            תדליק את הדוד ביום שני הקרוב ב-20:00 = yes: on heater @ 20:00 mon once
            תדליק את הדוד ביום ב' ב-20:00 = often: on heater @ 20:00 mon
            תדליק את הדוד במוצאי שבת ב-20:00 = say later
            תדליק את הדוד כל שבוע ב-20:00 = say days
            תדליק את הדוד פעם אחת ב-20:00 = yes: on heater @ 20:00
            תדליק את הדוד רק מחר ב-20:00 = yes: on heater @ 20:00 +1d""")

    def test_hours_as_people_say_them(self):
        self.check(homes.big(), """
            תדליק את הדוד בשש ורבע בערב = yes: on heater @ 18:15
            תדליק את הדוד ברבע לשבע בערב = yes: on heater @ 18:45
            תדליק את הדוד בעשרה לשש בבוקר = yes: on heater @ 05:50
            תדליק את הדוד בשש ועשרים בבוקר = yes: on heater @ 06:20
            תדליק את הדוד בשש ועשר דקות בבוקר = yes: on heater @ 06:10
            תדליק את הדוד שש ועשר בבוקר = yes: on heater @ 06:10
            תדליק את הדוד בשתים עשרה = part: on heater @ 12:00?
            > בצהריים = yes: on heater @ 12:00
            תדליק את הדוד בשתים עשרה וחצי = part: on heater @ 12:30?
            > בחצות = yes: on heater @ 00:30
            תדליק את הדוד בעשרים וארבע דקות = say later
            תדליק את הדוד בצהריים = yes: on heater @ 12:00
            תדליק את הדוד בשבע לשעה = part: on heater @ 07:00? 60min
            תדליק את הדוד בשבע לעשר דקות = part: on heater @ 07:00? 10min
            > 19:00 = yes: on heater @ 19:00 10min
            > לא = say dropped
            תדליק את הדוד בשבע לעשר דקות = part: on heater @ 07:00? 10min
            > בבוקר = yes: on heater @ 07:00 10min
            > לא, בשמונה בבוקר = yes: on heater @ 08:00 10min
            > מחר = yes: on heater @ 08:00 10min +1d
            > לשעתיים = yes: on heater @ 08:00 120min +1d
            > כן תשמור = save
            תדליק את הדוד בשבע בבוקר = yes: on heater @ 07:00
            > אולי = HA
            תדליק את הדוד בשבע בבוקר = yes: on heater @ 07:00
            > מה דולק במרתף = list on cellar_ac,cellar_lamp,heater
            תדליק את הדוד בשבע בבוקר = yes: on heater @ 07:00
            > תכבה את הדוד = off heater""")

    def test_which_of_a_room_with_a_group(self):
        """A group with a light from elsewhere is switched only by its name. When it is the same lights, it is what was meant."""
        home = homes.big()
        home.group("light.reading", "group", "פינת קריאה", ["light.library_lamp", "light.garden_lamp"], area="library")
        self.check(home, """
            תדליק את האור בספרייה ב-19:00 = yes: on library_lamp,shade_spot @ 19:00
            > רק המנורה = yes: on library_lamp @ 19:00
            תדליק את פינת קריאה ב-19:00 = yes: on reading @ 19:00
            > מחר = yes: on reading @ 19:00 +1d""")
        home.group("light.both", "group", "שתיהן", ["light.library_lamp", "light.shade_spot"])
        self.check(home, """
            תדליק את האור בספרייה ב-19:00 = yes: on both @ 19:00""")

    def test_which_device_and_what_is_not_a_timing(self):
        self.check(homes.big(), """
            תדליק את המזגן בשבע בערב = ask room on
            > במרתף = yes: on cellar_ac @ 19:00
            תדליק את האור ב-19:00 = ask room on
            > במרתף = yes: on cellar_lamp @ 19:00
            > מחר = yes: on cellar_lamp @ 19:00 +1d
            תדליק את כל האורות ב-19:00 = yes: on 11 things @ 19:00
            תכבה את המזגנים למעלה כל לילה ב-02:00 = yes: off upper_acs @ 02:00 daily
            תכבה הכל ב-23:00 = yes: off 20 things @ 23:00
            תכבה את האורות במרתף ובגינה ב-23:00 = yes: off cellar_lamp,garden_lamp @ 23:00
            תדליק את האור בספרייה ב-19:00 = yes: on library_lamp,shade_spot @ 19:00
            > כולם = yes: on library_lamp,shade_spot @ 19:00
            תדליק את האור בספרייה כל יום ב-19:00 = yes: on library_lamp,shade_spot @ 19:00 daily
            > הספוט = yes: on shade_spot @ 19:00 daily
            תדליק את הדוד בתוך שעה = say later
            תדליק את הדוד לפני שש = say later
            תדליק את האור במרתף אחרי שבת = say later
            תעצור את התריס ב-20:00 = say not_so
            תסגור את התריס בשקיעה = yes: close shade @ sunset
            תסגור את התריס בשקיעה עד 23:00 = say only_on
            תדליק את האור במרתף ב-20:00 לשעה = yes: on cellar_lamp @ 20:00 60min
            תדליק את הדוד יום יום ב-06:00 ל-90 דקות = yes: on heater @ 06:00 90min daily
            תשטוף את הדוד ב-20:00 = say not_understood [תשטוף]
            תזכיר לי לכבות את הדוד ב-20:00 = say not_understood [תזכיר]
            תוסיף חלב לרשימה מחר = HA
            מה השעה עכשיו = HA
            מתי הדוד נדלק מחר = say not_understood [מחר]
            אל תדליק את הדוד מחר ב-20:00 = say not
            תדליק את האור בשני חדרים = HA
            תדליק את הדוד ב 20:00 ב 21:00 = say later
            תדליק דוד לשעה = on heater 60min""")

    def test_by_the_sun(self):
        self.check(homes.big(), """
            תדליק את האור בגינה משקיעה עד זריחה כל יום = yes: on garden_lamp @ sunset -sunrise daily
            כל יום תדליק את האור בגינה בשקיעה ותכבה בזריחה = yes: on garden_lamp @ sunset -sunrise daily
            תדליק את האור בגינה כל יום בשקיעה ל-8 שעות = yes: on garden_lamp @ sunset 480min daily
            תדליק את האור בגינה כל יום חוץ משבת מהשקיעה עד הזריחה = yes: on garden_lamp @ sunset -sunrise sun,mon,tue,wed,thu,fri
            תדליק את האור בגינה מהשקיעה עד הזריחה = yes: on garden_lamp @ sunset -sunrise
            תדליק את האור בגינה בשקיעת השמש = yes: on garden_lamp @ sunset
            תדליק את האור בגינה בזמן השקיעה = yes: on garden_lamp @ sunset
            תדליק את האור בגינה לפני השקיעה = say later
            תדליק את האור בגינה שעה אחרי שקיעה כל ערב שבת = yes: on garden_lamp @ sunset+60 shabbat_eve
            תדליק את האור בגינה ב-19:00 ותכבה חצי שעה אחרי הזריחה כל יום = yes: on garden_lamp @ 19:00 -sunrise+30 daily
            תסגור את התריס כל יום בשקיעה = yes: close shade @ sunset daily
            תפתח את התריס כל יום חצי שעה אחרי הזריחה = yes: open shade @ sunrise+30 daily
            תדליק את האור בגינה עם רדת החשכה = HA
            תדליק את האור בגינה חצי שעה לפני שקיעת החמה = yes: on garden_lamp @ sunset-30
            תדליק את האור בגינה כל יום משקיעת השמש עד זריחת השמש = yes: on garden_lamp @ sunset -sunrise daily
            תכבה את האור בגינה כל יום בזריחת החמה = yes: off garden_lamp @ sunrise daily
            כל ערב שבת בשקיעה תדליק את האור בגינה = yes: on garden_lamp @ sunset shabbat_eve
            תדליק את הדוד שעה וחצי לפני השקיעה = yes: on heater @ sunset-90
            תדליק את המזגן במרתף על 24 כל יום שעה אחרי השקיעה = yes: on cellar_ac 24 @ sunset+60 daily
            תדליק את האור בגינה כל יום בשקיעה ותכבה ב-23:00 = yes: on garden_lamp @ sunset -23:00 daily
            תדליק את האור בגינה = on garden_lamp""")

    def test_words_about_time_in_a_name(self):
        home = homes.Home()
        home.room("hall", "מסדרון", "hall")
        for key, name in (("two", "אור 1-2"), ("night", "מנורת לילה"), ("shabbat", "אור שבת"), ("six", "ספוט 6")):
            home.light(key, name, "hall")
        self.check(home, """
            תדליק את אור 1-2 = on two
            תדליק את אור 1-2 ב-20:00 = yes: on two @ 20:00
            תדליק את מנורת הלילה = on night
            תדליק את מנורת לילה כל לילה ב-20:00 = yes: on night @ 20:00 daily
            תדליק את אור שבת = on shabbat
            תדליק את אור שבת כל שבת ב-20:00 = yes: on shabbat @ 20:00 shabbat
            תדליק את ספוט 6 בשש בערב = yes: on six @ 18:00""")
        self.check(V.awkward(), """
            תדליק את דוד השמש בשקיעת השמש = yes: on tank @ sunset
            תדליק את הטרקלין בשקיעה = yes: on salon1 @ sunset
            תדליק את האור בטרקלין ב-20:00 = yes: on salon_all @ 20:00""")


    def test_as_someone_really_asked(self):
        """Said to a phone; the first one was cut at a pause"""
        self.check(homes.big(), """
            תעשה לי תזמון שהאור ידלק שעה אחרי הזריחה ויכבה נגיד = ask room on
            > במרתף = end: on cellar_lamp @ sunrise+60 -?
            > בשמונה בערב = yes: on cellar_lamp @ sunrise+60 -20:00
            > כן = save
            תעשה לי תזמון לשבת שהאור נדלק שעה לפני שקיעה ונכבה בחצות = ask room on
            > במרתף = often: on cellar_lamp @ sunset-60 -00:00 shabbat
            > כל ערב שבת = yes: on cellar_lamp @ sunset-60 -00:00 shabbat_eve
            > לא, בכל שבת = yes: on cellar_lamp @ sunset-60 -00:00 shabbat
            תעשה תזמון שכל האורות ידלקו שעה לפני השקיעה עד חצות בשבת = often: on 11 things @ sunset-60 -00:00 shabbat
            > כל שבוע = yes: on 11 things @ sunset-60 -00:00 shabbat
            תדליק את האורות בכל ערב שבת שעה לפני השקיעה ועד חצות = ask room on
            > בכל הבית = yes: on 11 things @ sunset-60 -00:00 shabbat_eve
            > כן = save
            תגיד לי מה כרגע דלוק בבית = list on 21 things""")

    def test_asking_for_a_timing(self):
        self.check(homes.big(), """
            תזמון שהאור במרתף ידלק כל יום בשמונה בערב = yes: on cellar_lamp @ 20:00 daily
            תקבע תזמון לדוד כל יום בשש בבוקר לשעה = yes: on heater @ 06:00 60min daily
            תיצור תזמון חדש שהמזגן במרתף ידלק ב-19:00 על 24 = yes: on cellar_ac 24 @ 19:00
            תעשה תזמון שהתריס ייסגר בשקיעה = yes: close shade @ sunset
            תעשה תזמון שהדוד ייכבה כל יום בשש בבוקר = yes: off heater @ 06:00 daily
            תעשה תזמון להדליק את האור במרתף בשקיעה = yes: on cellar_lamp @ sunset
            אני רוצה תזמון שהאור במרתף ידלק בשקיעה = yes: on cellar_lamp @ sunset
            תעשה תזמון שבכל יום בשבע בערב האור בגינה נדלק ובעשר נכבה = yes: on garden_lamp @ 19:00 -22:00 daily
            תעשה תזמון שהאור בגינה ידלק בשבע בערב ובעשר יכבה = yes: on garden_lamp @ 19:00 -22:00
            תדליק את האור בגינה בשבע בערב ואחרי שעה תכבה אותו = yes: on garden_lamp @ 19:00 60min
            תעשה תזמון שהאורות במרתף ובגינה ידלקו בשקיעה ויכבו בחצות = yes: on cellar_lamp,garden_lamp @ sunset -00:00
            תעשה תזמון שהאור במרתף ידלק = hour: on cellar_lamp @
            > בשקיעה = yes: on cellar_lamp @ sunset
            תעשה לי תזמון לאור במרתף = ask verb
            > תדליק = hour: on cellar_lamp @
            > בשמונה בערב = yes: on cellar_lamp @ 20:00
            תעשה לי תזמון = say which_timing
            תעשה תזמון שהאור במרתף לא ידלק בשבת = say not
            תבטל את התזמון של האור במרתף = HA
            תשים טיימר לעשר דקות = HA
            האור במרתף נדלק ב-19:00 = HA""")

    def test_and_off_but_not_when(self):
        self.check(homes.big(), """
            תדליק את האור במרתף בשקיעה עד = end: on cellar_lamp @ sunset -?
            > בחצות = yes: on cellar_lamp @ sunset -00:00
            תעשה תזמון שהאור במרתף ידלק בשקיעה ויכבה = end: on cellar_lamp @ sunset -?
            > אחרי שעה = yes: on cellar_lamp @ sunset 60min
            תעשה תזמון שהאור במרתף ידלק בשקיעה ויכבה = end: on cellar_lamp @ sunset -?
            > תכבה בעשר = yes: on cellar_lamp @ sunset -22:00
            תעשה תזמון שהאור במרתף ידלק בשקיעה ויכבה = end: on cellar_lamp @ sunset -?
            > בערב = end: on cellar_lamp @ sunset -?
            > בעשר = yes: on cellar_lamp @ sunset -22:00
            תעשה תזמון שהאור במרתף ידלק בשקיעה ויכבה = end: on cellar_lamp @ sunset -?
            > מחר = end: on cellar_lamp @ sunset -? +1d
            > לשעתיים = yes: on cellar_lamp @ sunset 120min +1d
            תעשה תזמון שהאור במרתף ידלק ויכבה = hour: on cellar_lamp @ -?
            > בשמונה בערב = end: on cellar_lamp @ 20:00 -?
            > בעשר = yes: on cellar_lamp @ 20:00 -22:00
            תעשה תזמון שהאור במרתף ידלק בשקיעה ויכבה = end: on cellar_lamp @ sunset -?
            > לא = say dropped""")

    def test_several_devices(self):
        """All are switched the same, so a boiler, which turns itself off, has a timing of its own. A reply can leave some out."""
        self.check(homes.big(), """
            תדליק את האור במרתף והמזגן במרתף ב-19:00 = yes: on cellar_ac,cellar_lamp @ 19:00
            תדליק את הדוד והאור במרתף ב-19:00 = say one
            תדליק את האור בספרייה ב-19:00 = yes: on library_lamp,shade_spot @ 19:00
            > לא, רק המנורה = yes: on library_lamp @ 19:00
            > מחר = yes: on library_lamp @ 19:00 +1d
            תדליק את כל האורות בשקיעה = yes: on 11 things @ sunset
            > רק במרתף = yes: on cellar_lamp @ sunset
            תדליק את כל האורות בשקיעה = yes: on 11 things @ sunset
            > תכבה את הדוד = off heater
            תדליק את כל האורות בשקיעה = yes: on 11 things @ sunset
            > קבוצה = HA
            תדליק את כל האורות בשקיעה = yes: on 11 things @ sunset
            > לא = say dropped""")


class English(V.Sentences):
    def test_timings(self):
        self.check(homes.big("en"), """
            Turn on the boiler every day at six for an hour = part: on heater @ 06:00? 60min daily
            > in the evening = yes: on heater @ 18:00 60min daily
            > yes = save
            turn on the boiler at 6 pm = yes: on heater @ 18:00
            turn on the boiler at 6:30 p.m. for half an hour = yes: on heater @ 18:30 30min
            turn on the boiler at 6:30 p.m. for 1/2 hour. = yes: on heater @ 18:30 30min
            turn on the boiler at 6:30 p.m. for ½ an hour = yes: on heater @ 18:30 30min
            turn the boiler on at 7 = part: on heater @ 07:00?
            turn on the boiler tomorrow morning at 6 = yes: on heater @ 06:00 +1d
            turn on the boiler tomorrow = hour: on heater @ +1d
            > at 6 am = yes: on heater @ 06:00 +1d
            turn on the boiler in an hour = yes: on heater @ wait+60
            turn off the boiler in half an hour = yes: off heater @ wait+30
            turn on the boiler an hour from now for 20 minutes = yes: on heater @ wait+60 20min
            turn on the light in the cellar at sunset = yes: on cellar_lamp @ sunset
            turn on the light in the cellar half an hour before sunset until 11 pm = yes: on cellar_lamp @ sunset-30 -23:00
            turn on the light in the cellar from 6 to 8 in the evening = yes: on cellar_lamp @ 18:00 -20:00
            turn on the light in the cellar from 6 pm until midnight = yes: on cellar_lamp @ 18:00 -00:00
            turn on the light in the cellar at 6 pm and turn it off at 8 = yes: on cellar_lamp @ 18:00 -20:00
            turn on the light in the cellar at 6 pm and turn it off after an hour = yes: on cellar_lamp @ 18:00 60min
            turn on the cellar light every evening at quarter past seven = yes: on cellar_lamp @ 19:15 daily
            turn on the cellar light at half past six in the evening = yes: on cellar_lamp @ 18:30
            turn on the cellar light at ten to six in the evening = yes: on cellar_lamp @ 17:50
            turn on the boiler on Friday at 3 pm for two hours = often: on heater @ 15:00 120min fri
            > every week = yes: on heater @ 15:00 120min fri
            turn on the boiler on Sundays and Tuesdays at 6 am = yes: on heater @ 06:00 sun,tue
            turn on the boiler Sunday to Thursday at 6 am = yes: on heater @ 06:00 sun,mon,tue,wed,thu
            turn on the boiler from Sunday to Thursday at 6 am = yes: on heater @ 06:00 sun,mon,tue,wed,thu
            turn on the boiler on weekdays at 6 am = yes: on heater @ 06:00 daily not_holy
            turn on the boiler every day except Saturday at 6 am = yes: on heater @ 06:00 sun,mon,tue,wed,thu,fri
            turn on the boiler every day except on Shabbat and holidays at 6 am = yes: on heater @ 06:00 daily not_holy
            turn on the boiler next Friday at 3 pm = yes: on heater @ 15:00 fri once next
            turn on the boiler this Friday at 3 pm = yes: on heater @ 15:00 fri once
            turn on the boiler on Shabbat eve at 3 pm = often: on heater @ 15:00 shabbat_eve
            > just this time = yes: on heater @ 15:00 shabbat_eve once
            turn on the boiler every Friday at 3 pm = yes: on heater @ 15:00 fri
            set the cellar AC to 24 degrees at 7 pm = yes: on cellar_ac 24 @ 19:00
            turn on the cellar AC at 23 = say unclear [23]
            turn off the cellar AC at 23 = yes: off cellar_ac @ 23:00
            turn off the cellar AC tonight at 11 = yes: off cellar_ac @ 23:00 +0d
            turn on the cellar light tonight = hour: on cellar_lamp @ +0d night
            > at 9 = yes: on cellar_lamp @ 21:00 +0d
            turn off everything at 11 pm = yes: off 20 things @ 23:00
            turn on the boiler at 6 o'clock = part: on heater @ 06:00?
            turn on the boiler once at 18:00 = yes: on heater @ 18:00
            don't turn on the boiler tomorrow at 6 pm = say not
            turn on the boiler at noon for an hour = yes: on heater @ 12:00 60min
            turn on the boiler at 12 = part: on heater @ 12:00?
            > noon = yes: on heater @ 12:00
            turn on the cellar light and turn it off = say one
            turn on the boiler = on heater
            what time is it = HA
            when does the boiler turn on tomorrow = say not_understood [tomorrow]
            turn on the cellar light at 8 pm until 11 = yes: on cellar_lamp @ 20:00 -23:00
            turn on the cellar light until 11 pm = say until""")

    def test_asking_for_a_timing(self):
        self.check(homes.big("en"), """
            make a timing that the cellar light will turn on at sunset and turn off at midnight = yes: on cellar_lamp @ sunset -00:00
            make a schedule to turn on the cellar light at sunset = yes: on cellar_lamp @ sunset
            create a schedule for all lights to turn on at sunset every day = yes: on 11 things @ sunset daily
            > just the garden = yes: on garden_lamp @ sunset daily
            turn on the lights in the library at sunset = yes: on library_lamp,shade_spot @ sunset
            > only the spot = yes: on shade_spot @ sunset
            turn on the cellar light at sunset and turn it off = end: on cellar_lamp @ sunset -?
            > at 11 pm = yes: on cellar_lamp @ sunset -23:00
            make a timing = say which_timing
            set a timer for ten minutes = HA
            tell me what is on = list on 21 things""")

    def test_by_the_sun(self):
        self.check(homes.big("en"), """
            turn on the garden light from sunset to sunrise every day = yes: on garden_lamp @ sunset -sunrise daily
            turn on the garden light every day at sunset and turn it off an hour before sunrise = yes: on garden_lamp @ sunset -sunrise-60 daily
            turn on the garden light at sundown = yes: on garden_lamp @ sunset
            turn on the garden light before sunset = say later
            turn on the garden light 45 minutes before sunset on Shabbat eve every week = yes: on garden_lamp @ sunset-45 shabbat_eve""")


if __name__ == "__main__":
    unittest.main()
