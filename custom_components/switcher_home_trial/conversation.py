"""Speaking or writing to the home: Home Assistant's Assist, answered by this integration.

voice_timing.py and voice_rules.py say what a sentence asks, voice_texts.py what is answered. A timing (voice_plan.py) is read
back, and saved only after a yes. Everything is done as whoever speaks, and ACs and boilers only through this integration's own
switches. A sentence that isn't about this home's Switcher devices goes on to Home Assistant's own assistant, so whatever that
one knows keeps working. No AI model, and nothing leaves the home.
"""

import asyncio
from dataclasses import replace
import logging
from time import monotonic

from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.components import conversation
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er, intent
from homeassistant.util import dt as dt_util

from . import timings, voice_plan, voice_rules, voice_texts, voice_timing
from .ac_settings import NotPossible
from .const import DOMAIN, SERVICE_TURN_ON_WITH, SWITCHER
from .days import entity_ids
from .names import is_hebrew, shown_name
from .switch import switcher_id
from .voice_home import Row, home_of
from .voice_rules import AC, BOILER, CLOSE, COVER, LIGHT, OFF, ON, OPEN, Do, Look, Say
from .voice_timing import Save

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0
LONGEST_NAME = 40    # of several devices, in a timing's name
REPLY_WITHIN = 300   # seconds, as Home Assistant keeps a conversation
COVER_ACTION = {OPEN: "open_cover", CLOSE: "close_cover", voice_rules.STOP: "stop_cover"}
NO_STATE = (STATE_UNAVAILABLE, STATE_UNKNOWN)
NOT_KNOWN = (intent.IntentResponseErrorCode.NO_INTENT_MATCH, intent.IntentResponseErrorCode.NO_VALID_TARGETS)   # to Home Assistant's own assistant


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Voice(entry)])


class Voice(conversation.ConversationEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "voice"
    _attr_icon = "mdi:microphone-message"

    def __init__(self, entry):
        self.entry = entry
        self._attr_unique_id = f"{entry.entry_id}-voice"
        self._asked = {}     # {conversation ID: (what the question back needs, when it was asked, whether in Hebrew)}

    @property
    def supported_languages(self):
        return ["en", "he"]

    async def _async_handle_message(self, user_input, chat_log):
        now, talk = monotonic(), chat_log.conversation_id
        self._asked = {i: a for i, a in self._asked.items() if now - a[1] < REPLY_WITHIN}
        kept, _, asked_in_hebrew = self._asked.pop(talk, (None, 0, False))
        hebrew = voice_texts.in_hebrew(user_input.text, user_input.language)
        home = self._home(hebrew or asked_in_hebrew)
        found = voice_timing.understand(user_input.text, home, kept)
        if found is None or isinstance(found, Say) and found.others:
            result = await conversation.async_converse(
                self.hass, user_input.text, talk, user_input.context, language="he" if hebrew else user_input.language,
                agent_id=conversation.HOME_ASSISTANT_AGENT, device_id=user_input.device_id, satellite_id=user_input.satellite_id)
            if found is None or result.response.error_code not in NOT_KNOWN:
                return result
        hebrew = hebrew or asked_in_hebrew       # the reply can be only a name in English
        said, kept = await self._answer(found, home, hebrew, user_input.context)
        if kept:
            self._asked[talk] = kept, now, hebrew
        chat_log.async_add_assistant_content_without_tools(conversation.AssistantContent(agent_id=user_input.agent_id, content=said))
        response = intent.IntentResponse(language=user_input.language)
        response.async_set_speech(said)
        return conversation.ConversationResult(response, talk, continue_conversation=kept is not None)

    async def _answer(self, found, home, hebrew, context):
        """What is said, and when that is a question, what its reply needs"""
        if isinstance(found, Do):
            return await self._do(found, home, hebrew, context), None
        if isinstance(found, Look):
            return self._look(found, home, hebrew), None
        if isinstance(found, Say):
            return voice_texts.refuse(hebrew, found.why, found.words, found.family, found.where, found.roomless), None
        if isinstance(found, Save) or found.kept.do:
            return await self._timing(found.kept, home, hebrew, context, save=isinstance(found, Save))
        rooms = [home.rooms[r][0] for r in found.kept.rooms]
        said = voice_texts.ask(hebrew, found.kept.needs, found.kept.verb, [(t.family, home.label(t)) for t in found.things], rooms)
        return said, found.kept

    def _home(self, hebrew):
        """The same entities as the home page shows, with their names and their rooms'. The first name is the one that is answered with"""
        def ordered(names):
            return tuple(sorted(dict.fromkeys(n for n in names if n), key=lambda n: is_hebrew(n) != hebrew))

        entities, devices, rows = er.async_get(self.hass), dr.async_get(self.hass), []
        for entity in entities.entities.values():
            state = self.hass.states.get(entity.entity_id)
            if state is None or entity.platform not in (SWITCHER, DOMAIN, "group") or entity.hidden_by or entity.entity_category:
                continue
            device = devices.async_get(entity.device_id) if entity.device_id else None
            names = [shown_name(self.hass, entity.entity_id), entity.name, *(a for a in entity.aliases if isinstance(a, str))]
            if device and entity.platform == SWITCHER and entity.domain != "light":   # a device can have two lights
                names.append(device.name_by_user or device.name)
            members = state.attributes.get(ATTR_ENTITY_ID)
            rows.append(Row(
                entity.entity_id, entity.platform, ordered(names), entity.device_id,
                entity.area_id or (device.area_id if device else None), tuple(members) if isinstance(members, (list, tuple)) else None,
                bool(device) and "plug" in (device.model or "").lower()))
        return home_of(rows, {a.id: ordered((a.name, *sorted(a.aliases))) for a in ar.async_get(self.hass).async_list_areas()})

    # --- switching ---

    async def _do(self, asked, home, hebrew, context):
        by_id, minutes = {t.id: t for t in home.things}, []
        # An AC group is each of its ACs, so the answer says which one failed
        switched = {t.id: [by_id[m] for m in t.members if m in by_id] if t.kind == "ac_group" else [t] for t in asked.things}
        each = {t.id: t for things in switched.values() for t in things}
        why = dict(zip(each, await asyncio.gather(*(self._switch(t, asked, context, minutes) for t in each.values()))))
        failed = [(home.label(each[i]), reason) for i, reason in why.items() if reason]
        for group in asked.things:
            if group.kind == "light_group":          # it leaves out those that aren't connected, without a word
                failed += [(home.label(by_id[m]), "not_connected") for m in group.members if m in by_id and not why[group.id] and self._gone(m)]
        done = [(t.family, home.label(t)) for t in asked.things if any(not why[one.id] for one in switched[t.id])]
        sent = min(minutes, default=None)
        return voice_texts.done(
            hebrew, asked.verb, done, failed, asked.settings, sent, less=bool(asked.minutes and sent and sent < asked.minutes))

    def _gone(self, entity_id):
        state = self.hass.states.get(entity_id)
        return state is None or state.state == STATE_UNAVAILABLE

    async def _switch(self, thing, asked, context, minutes):
        """Why it wasn't switched, or None. An action skips an entity that isn't there without an error, so that is checked first."""
        if thing.entity is None:
            return "not_connected" if self._gone(thing.id) else "not_set_up"
        if self._gone(thing.entity):
            return "not_connected"
        try:
            if thing.family == BOILER and asked.verb == ON:
                await self._may_switch(thing.entity, context)
                boiler = self.entry.runtime_data.boilers[switcher_id(self.hass, thing.entity)]
                boiler.async_set_context(context)
                minutes.append(await boiler.async_turn_on_for(asked.minutes or boiler.minutes))
                return None
            if thing.family == AC and asked.verb == ON:
                action = DOMAIN, SERVICE_TURN_ON_WITH
            elif thing.family == COVER:
                action = COVER, COVER_ACTION[asked.verb]
            else:
                action = LIGHT if thing.family == LIGHT else "switch", f"turn_{asked.verb}"
            settings = asked.settings if thing.family == AC else {}
            await self.hass.services.async_call(*action, {ATTR_ENTITY_ID: thing.entity, **settings}, blocking=True, context=context)
        except Unauthorized:
            return "not_allowed"
        except ServiceValidationError:
            return "no_code" if asked.settings else "failed"
        except HomeAssistantError as err:
            _LOGGER.warning("Asked by voice, and failed: %s", err)
            return "failed"
        return None

    async def _may_switch(self, entity_id, context):
        """What Home Assistant checks by itself for an action"""
        user = await self.hass.auth.async_get_user(context.user_id) if context.user_id else None
        if user and not user.permissions.check_entity(entity_id, POLICY_CONTROL):
            raise Unauthorized(context=context, entity_id=entity_id, permission=POLICY_CONTROL)

    # --- timings ---

    async def _timing(self, kept, home, hebrew, context, save):
        """Like _answer"""
        if timings.schedules(self.hass) is None:
            return voice_texts.no_when(hebrew, None), None
        by_id = {t.id: t for t in home.things}
        asked = [by_id.get(t.id, t) for t in kept.do.things]
        things = tuple(t for t in asked if t.entity)    # one that only isn't connected now can have a timing
        left_out = [(home.label(t), "not_connected" if self._gone(t.id) else "not_set_up") for t in asked if not t.entity]
        if left_out and (save or not things):
            return voice_texts.done(hebrew, ON, [], left_out), None
        names = [(t.family, home.label(t)) for t in things]
        name = voice_texts.listed(hebrew, names)
        try:
            for thing in things:
                await self._may_switch(thing.entity, context)
            if save:
                return await self._save(kept, things, names, hebrew, context), None
            if kept.needs != "yes":
                return voice_texts.ask_when(hebrew, kept.needs, kept.when), kept
            settings = self._settings(things, kept.do.settings) if kept.do.settings else {}
        except Unauthorized:
            return voice_texts.not_done(hebrew, name, "not_allowed"), None
        except NotPossible:
            return voice_texts.not_done(hebrew, name, "no_code"), None
        boilers = [self.entry.runtime_data.boilers.get(switcher_id(self.hass, t.entity)) for t in things if t.family == BOILER]
        now = dt_util.now()
        plan = voice_plan.plan(kept.do, kept.when, now, timings.sun(self.hass), min((b.minutes for b in boilers if b), default=None))
        if isinstance(plan, str):
            return voice_texts.refuse(hebrew, plan), None
        if voice_plan.needs_day_type(plan) and not self._day_type():
            return voice_texts.refuse(hebrew, "days"), None
        do = replace(kept.do, things=things, settings=settings)
        return voice_texts.read_back(hebrew, name, plan, settings, now.date(), left_out), replace(kept, do=do, plan=plan)

    async def _save(self, kept, things, names, hebrew, context):
        now, sun = dt_util.now(), timings.sun(self.hass)
        plan = voice_plan.again(kept.plan, now, sun)
        if isinstance(plan, str):
            return voice_texts.refuse(hebrew, plan)
        title = voice_texts.title(hebrew, voice_texts.listed(hebrew, names, LONGEST_NAME), plan, {s["name"] for s in timings.schedules(self.hass)})
        made = voice_plan.schedule(plan, [t.entity for t in things], title, kept.do.settings, self._day_type(), now, sun)
        try:
            await timings.async_add(self.hass, made, context)
        except Unauthorized:
            raise
        except HomeAssistantError as err:
            _LOGGER.warning("A timing asked by voice wasn't saved: %s", err)
            return voice_texts.refuse(hebrew, "save_failed")
        return voice_texts.saved(hebrew, plan.start if plan.start != kept.plan.start else None, now.date(), once=bool(plan.once))

    def _day_type(self):
        return entity_ids(self.hass, self.entry).get("day_type")

    def _settings(self, things, asked):
        """All that the AC will be sent, so that the timing stays as it was read back. Several ACs can differ in what wasn't said."""
        switches = self.entry.runtime_data.switches
        acs = [switches[i] for t in things for m in t.members or [t.entity] if (i := switcher_id(self.hass, m)) in switches]
        sent = [{k: v for k, v in ac.sends(**asked).items() if v is not None} for ac in acs]
        return sent[0] if sent and all(s == sent[0] for s in sent) else asked

    # --- answering ---

    def _look(self, asked, home, hebrew):
        by_id = {t.id: t for t in home.things}
        if asked.what == "temperature":
            return voice_texts.temperatures(hebrew, [(home.label(t), self._attribute(t.id, "current_temperature")) for t in self._single(asked.things, by_id)])
        if asked.what == "list":
            state = {t: self._state(t) for t in asked.things}
            return voice_texts.which_are(
                hebrew, asked.to, [(t.family, home.label(t)) for t, s in state.items() if s == asked.to], [home.label(t) for t, s in state.items() if s is None])
        if asked.what == "when":
            return self._when(asked, home, hebrew, by_id)
        found = []
        for t in asked.things:
            on = self._state(t) == ON
            found.append((home.label(t), self._state(t), self._attribute(t.id, "temperature") if on and t.kind == AC else None,
                          self._off_at(t) if on and t.kind == BOILER else None))
        return voice_texts.states(hebrew, found)

    @staticmethod
    def _single(things, by_id):
        """With a group's own members in its place"""
        return list(dict.fromkeys(one for t in things for one in ([by_id[m] for m in t.members if m in by_id] or [t])))

    def _attribute(self, entity_id, name):
        state = self.hass.states.get(entity_id)
        return state and state.attributes.get(name)

    def _state(self, thing):
        """ON, OFF, OPEN or CLOSE; None when it isn't known"""
        state = self.hass.states.get(thing.entity or thing.id)
        if state is None or state.state in NO_STATE:
            return None
        if thing.family == COVER:
            return CLOSE if state.state == "closed" else OPEN
        return OFF if state.state == "off" else ON

    def _off_at(self, boiler):
        """When the boiler's Switcher turns it off, from the Switcher integration's own sensor. For some seconds after it was
        turned on, the sensor still has the time before."""
        switch = self.hass.states.get(boiler.entity or boiler.id)
        registry = er.async_get(self.hass)
        entity = registry.async_get(boiler.id)
        for sensor in er.async_entries_for_device(registry, entity.device_id) if entity and entity.device_id else []:
            state = self.hass.states.get(sensor.entity_id)
            if sensor.translation_key == "shutdown_time" and state and state.last_reported >= switch.last_changed and (
                    at := dt_util.parse_datetime(state.state)):
                return dt_util.as_local(at)
        return None

    def _when(self, asked, home, hebrew, by_id):
        things = [t for t in self._single(asked.things, by_id) if t.family != COVER]
        if not things or timings.schedules(self.hass) is None:
            return voice_texts.no_when(hebrew, None if things else COVER)
        now = dt_util.utcnow()
        coming, unsure = timings.upcoming(self.hass, self.entry, now)
        today, found = dt_util.as_local(now).date(), []
        for t in things:
            state, turns, by_itself = self._state(t), {}, False
            for on, wanted in coming.get(t.entity, {}).items():
                turns[ON if on else OFF] = dt_util.as_local(wanted.since)
            if t.kind == BOILER and state == ON:
                if at := self._off_at(t):
                    turns[OFF] = min(at, turns.get(OFF, at))
                else:
                    by_itself = asked.to != ON
            # "When does it turn off" of one that is off now is also when it turns on
            shown = [k for k in (ON, OFF) if k in turns and (asked.to in (None, k) or state == asked.to)]
            found.append({"name": home.label(t), "state": state, "unsure": t.entity in unsure, "by_itself": by_itself,
                          "next": [(k, voice_texts.at(hebrew, turns[k], today)) for k in sorted(shown, key=turns.get)]})
        if len(found) > voice_rules.MOST_CHOICES:
            found = [f for f in found if f["next"] or f["unsure"]] or found[:1]
        return voice_texts.when(hebrew, asked.to, found)
