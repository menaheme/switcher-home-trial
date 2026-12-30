"""Tests for voice_rules.py and voice_home.py: what a sentence asks of a made-up home.

A line is a sentence and what is understood. One that starts with ">" is the reply to the question before it.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import homes  # noqa: E402
import voice as V  # noqa: E402


class Sentences(unittest.TestCase):
    def check(self, made_up, lines):
        home, kept = V.home_of(made_up), None
        for line in lines.strip().splitlines():
            text, _, wanted = (part.strip() for part in line.partition(" = "))
            reply = text.startswith(">")
            with self.subTest(text):
                found = V.RULES.understand(text.lstrip("> "), home, kept if reply else None)
                self.assertEqual(V.shown(found), wanted)
                kept = getattr(found, "kept", None)


class Switching(Sentences):
    def test_one_device_or_all_of_a_room(self):
        self.check(homes.big(), """
            תדליק את האור במרתף = on cellar_lamp
            תכבי את המנורה בחדר עבודה = off study_lamp
            תכבה את האורות במרתף ובגינה = off cellar_lamp,garden_lamp
            תדליק את האור בספרייה = on library_lamp,shade_spot
            תדליק את הספוט = on shade_spot
            תדליק את השקע = on iron
            תכבה את האור והמזגן בספרייה = off library_ac,library_lamp,shade_spot
            תדליק את האור במרתף ואת המזגן בגינה = say one
            אפשר לכבות את המזגן במרתף בבקשה? = off cellar_ac""")

    def test_everything(self):
        self.check(homes.big(), """
            תכבה את כל המזגנים = off 8 things
            תכבה את המזגנים למעלה = off upper_acs
            תכבה את כל האורות = off 11 things
            תכבה הכל = off 20 things
            תכבה את כל המכשירים = off 20 things
            תכבה הכל במרתף = off cellar_ac,cellar_lamp,heater
            תדליק הכל = ask what on
            תכבה את כל המתגים = say not_understood [המתגים]""")

    def test_an_ac_with_settings(self):
        self.check(homes.big(), """
            מזגן במרתף על 23 = on cellar_ac 23
            מזגן במרתף עשרים ושלוש = on cellar_ac 23
            שים את המזגן בספרייה על קירור 24 מאוורר חזק = on library_ac cool 24 high
            תעביר את המזגן במרתף לחימום = on cellar_ac heat
            תחמם את הספרייה ל-25 = on library_ac heat 25
            תדליק את המזגנים למטה על 25 = on lower_acs 25
            תנמיך את המזגן במרתף = ask degrees on
            > 22 = on cellar_ac 22
            מזגן במרתף על 40 = say degrees
            תדליק את המזגן במרתף ב-23 = say unclear [23]""")

    def test_a_boiler_for_a_time(self):
        self.check(homes.big(), """
            תדליק את הדוד = on heater
            תדליק דוד לשעה = on heater 60min
            תדליק את הדוד לחצי שעה = on heater 30min
            תדליק את הדוד לשעה ורבע = on heater 75min
            תדליק את הדוד לשעה ו20 דקות = on heater 80min
            תדליק דוד לשלוש שעות = on heater 180min
            תפעיל טיימר לדוד לשעתיים = on heater 120min
            תחמם מים = on heater
            תדליק מים חמים = on heater
            תדליק דוד ל-0 דקות = say not_understood [0]
            תדליק את האור במרתף לשעה = say only_boiler""")

    def test_a_shutter(self):
        self.check(V.awkward(), """
            תסגור את התריס = ask which close
            > בטרקלין = close salon_shade
            תסגור את כל התריסים = close salon_shade,tower_shade
            תרים את התריס בטרקלין = open salon_shade
            תעצור את התריס בטרקלין = stop salon_shade
            תדליק את התריס = say not_so""")

    def test_awkward_names(self):
        self.check(V.awkward(), """
            תדליק את האור בטרקלין = on salon1,salon2
            תדליק את הטרקלין = on salon1
            תדליק את אורות הטרקלין = on salon_all
            תדליק את המזגן בטרקלין = on salon_ac
            תדליק את הדלפק = on kitchen2
            תדליק את האור במזווה = on kitchen1,kitchen2
            תדליק את האור במגדל = on tower1
            תדליק את המזגן במגדל = on tower_ac
            תדליק את האור בממד = on shelter1
            תדליק את התאורה בסיפון = on deck1
            תדליק את דוד השמש לשעה = on tank 60min
            תכבה את המקרר = off fridge
            תכבה הכל = off 10 things
            תפתח את האור בטרקלין = on salon1,salon2
            תסגור את האור בטרקלין = off salon1,salon2""")

    def test_a_home_without_rooms_yet(self):
        self.check(homes.fresh(), """
            תדליק את האור בסלון = on a0,b0
            תשים 23 במזגן של הסלון = on c0 23
            תדליק את הקיר בסלון = on b0
            תדליק את המזגן = ask room on
            > הורים = on c2
            תכבה את האור = ask room off
            > במטבח = off a1,b1""")

    def test_english(self):
        self.check(homes.big("en"), """
            Turn on the light in the cellar = on cellar_lamp
            turn off all the ACs = off 8 things
            turn off the upper ACs = off upper_acs
            set the cellar air conditioner to 23 degrees = on cellar_ac 23
            turn on the boiler for half an hour = on heater 30min
            turn the boiler on at 7 = say later
            don't turn on the boiler = say not
            close the shutter = close shade
            turn on the AC = ask room on
            > study = on study_ac
            turn off everything = off 20 things""")


class NotDone(Sentences):
    def test_later_is_never_now(self):
        self.check(homes.big(), """
            תדליק את הדוד בעוד שעה = say later
            תדליק את הדוד בשעה 7 = say later
            תדליק את הדוד בשש = say later
            תדליק את הדוד ב-7 = say later
            תדליק את האור במרתף בשבע = say later
            תדליק את הדוד ב-7:00 = say later
            תדליק את הדוד מחר = say later
            תכבה את הדוד בעוד חצי שעה = say later
            תכבה את המזגן במרתף ב-23 = say later
            תדליק את האור במרתף בערב = say later
            תדליק את האור במרתף בשבת = say later
            תכבה את המזגן במרתף אם הוא דולק = say later""")

    def test_not_and_except(self):
        self.check(homes.big(), """
            אל תדליק את הדוד = say not
            תכבה הכל חוץ מהמזגן = say except
            תדליק ותכבה את האור במרתף = say one""")

    def test_a_sentence_with_an_ac_or_a_boiler_never_goes_on(self):
        self.check(homes.big(), """
            תדליק מזגן במזווה = say not_understood [במזווה]
            הוסף דוד לרשימה = say not_understood [הוסף לרשימה]
            תזכיר לי לכבות את הדוד = say not_understood [תזכיר]
            תשטוף את הדוד = say not_understood [תשטוף]""")

    def test_what_is_not_about_this_home_goes_on(self):
        self.check(homes.big(), """
            מה השעה = HA
            מה מזג האוויר = HA
            תוסיף חלב לרשימת הקניות = HA
            תדליק את הטלוויזיה = HA
            תדליק = HA
            כן = HA
            תפעיל טיימר לשעה = HA""")
        self.check(homes.lights_only(), """
            תדליק את המזגן = HA
            תדליק את הדוד = HA""")


class Replies(Sentences):
    def test_what_was_missing(self):
        self.check(homes.big(), """
            המזגן בגינה = ask verb
            > תדליק = on garden_ac
            תדליק במרתף = ask what on
            > את האור = on cellar_lamp
            תכבה את האור = ask room off
            > בכל הבית = off 11 things""")

    def test_dropping_it(self):
        self.check(homes.big(), """
            תדליק את המזגן = ask room on
            > עזוב = say dropped""")

    def test_something_new_instead(self):
        self.check(homes.big(), """
            תדליק את המזגן = ask room on
            > תכבה את הדוד = off heater
            תדליק את המזגן = ask room on
            > מה השעה = HA""")

    def test_a_reply_that_is_no_room_switches_nothing_more(self):
        self.check(homes.lights_only(), """
            תדליק את האור = ask room on
            > אור = ask room on
            > בגינה = on garden_path,garden_wall""")


class Questions(Sentences):
    def test_what_is_on(self):
        self.check(V.awkward(), """
            מה דולק? = list on 11 things
            מה כבוי בטרקלין = list off salon1,salon2,salon_ac
            איזה אורות דולקים בטרקלין = list on salon1,salon2
            אילו תריסים פתוחים = list open salon_shade,tower_shade
            האם המזגנים דולקים = list on salon_ac,tower_ac
            האם הדוד דלוק? = state on tank
            התריס בטרקלין סגור? = state close salon_shade
            מה מצב הדוד = state tank
            על כמה המזגן בטרקלין? = state salon_ac
            למה האור בטרקלין דולק = HA""")

    def test_how_warm_it_is(self):
        self.check(V.awkward(), """
            כמה חם בטרקלין = temperature salon_ac
            מה הטמפרטורה בטרקלין? = temperature salon_ac
            כמה מעלות בחוץ = HA""")

    def test_when(self):
        self.check(V.awkward(), """
            מתי הדוד נדלק? = when on tank
            באיזו שעה הדוד נדלק = when on tank
            מתי המזגן בטרקלין נכבה = when off salon_ac
            מתי הדוד = when tank
            עד מתי הדוד דולק = when off tank
            כמה זמן נשאר לדוד? = when off tank
            what time does the boiler turn on = when on tank
            what time is it = HA""")


class TheHome(unittest.TestCase):
    def test_an_ac_and_a_boiler_are_switched_by_the_product_only(self):
        by_id = {t.id: t for t in V.home_of(homes.big()).things}
        self.assertEqual(by_id["climate.cellar_ac"].entity, "switch.cellar_ac")
        self.assertIsNone(by_id["climate.study_ac"].entity)       # not set up
        self.assertEqual((by_id["switch.heater"].kind, by_id["switch.heater"].entity), ("boiler", "switch.heater_timed"))
        self.assertEqual((by_id["switch.iron"].kind, by_id["switch.iron"].entity), ("plug", "switch.iron"))
        self.assertNotIn("switch.heater_timed", by_id)

    def test_another_brand_and_hidden_lights_are_left_out(self):
        things = {t.id for t in V.home_of(homes.lights_only()).things}
        self.assertFalse(things & {"light.not_a_switcher", "light.other_brand", "light.wall_repeat"})

    def test_a_name_that_repeats_is_shown_with_its_room(self):
        home = V.home_of(homes.big())
        labels = {t.id: home.label(t) for t in home.things}
        self.assertEqual((labels["light.cellar_lamp"], labels["switch.heater"]), ("מנורה (מרתף)", "דוד"))


if __name__ == "__main__":
    unittest.main()
