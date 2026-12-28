import base64
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from bridge import Tracker


def presence(uid, size, party="group"):
    data = {
        "partyPresenceData": {"partyId": party, "partySize": size},
        "matchPresenceData": {"sessionLoopState": "INGAME", "provisioningFlow": "Matchmaking"},
    }
    encoded = base64.b64encode(json.dumps(data).encode()).decode()
    return {"puuid": uid, "product": "valorant", "private": encoded}


class PartyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.match = {
            "MatchmakingData": {"QueueID": "competitive"},
            "ProvisioningFlow": "Matchmaking",
            "Players": [{"Subject": str(i), "TeamID": "Blue" if i < 5 else "Red"}
                        for i in range(10)],
        }
        self.riot = SimpleNamespace(puuid="0", glz="offline", local_get=AsyncMock(),
                                    remote_get=AsyncMock(return_value=self.match))
        self.tracker = Tracker(self.riot, peek=0, henrik=SimpleNamespace(enabled=False, key="", vivo=None))
        self.tracker.current_match_id = AsyncMock(return_value=("INGAME", "match"))
        self.tracker._decorate = AsyncMock()
        self.tracker.ricorda_lobby = Mock()

    async def update(self, size, *members):
        self.riot.local_get.return_value = {
            "presences": [presence(uid, size) for uid in ("0", *members)]
        }
        await self.tracker._read_presence_once()
        await self.tracker.refresh_roster()
        return self.tracker.state.roster

    def marked(self, roster):
        return {p["puuid"] for p in roster["allies"] if p["party"] and not p["me"]}

    async def test_full_stack_with_one_visible_friend(self):
        roster = await self.update(5, "1")
        self.assertEqual(self.marked(roster), {"1", "2", "3", "4"})
        self.assertTrue(roster["rankedFullStack"])
        self.assertFalse(any(p["party"] for p in roster["enemies"]))

    async def test_late_party_size_on_cached_roster(self):
        await self.update(None, "1")
        roster = await self.update(5, "1")
        self.assertTrue(roster["rankedFullStack"])
        self.assertEqual(len(self.marked(roster)), 4)
        await self.update(5, "1")
        self.riot.remote_get.assert_awaited_once()

    async def test_trio_duo_solo_on_cached_roster(self):
        self.assertEqual(self.marked(await self.update(3, "1")), {"1"})
        self.assertEqual(self.marked(await self.update(3, "1", "2")), {"1", "2"})
        self.assertEqual(self.marked(await self.update(3, "1")), {"1", "2"})
        self.assertEqual(self.marked(await self.update(2, "2")), {"2"})
        self.assertEqual(self.marked(await self.update(1)), set())
        self.riot.remote_get.assert_awaited_once()

    async def test_unranked_does_not_group_opponents(self):
        self.match["MatchmakingData"]["QueueID"] = "swiftplay"
        roster = await self.update(5)
        self.assertEqual(len(self.marked(roster)), 4)
        self.assertFalse(roster["rankedFullStack"])

    async def test_custom_match_does_not_infer_full_stack(self):
        self.match["ProvisioningFlow"] = "CustomGame"
        roster = await self.update(5, "1")
        self.assertEqual(self.marked(roster), {"1"})
        self.assertFalse(roster["rankedFullStack"])

    async def test_transient_empty_lobby_keeps_confirmed_trio(self):
        self.tracker._presence_party = "group"
        self.tracker._compagni = {"1", "2"}
        self.riot.remote_get.return_value = None
        await self.tracker.mostra_party()
        self.riot.remote_get.return_value = self.match
        self.assertEqual(self.marked(await self.update(3, "1")), {"1", "2"})

    async def test_missing_flow_uses_current_presence(self):
        del self.match["ProvisioningFlow"]
        roster = await self.update(5, "1")
        self.assertTrue(roster["rankedFullStack"])

    async def test_legacy_size_and_missing_friend_presence(self):
        data = {"partyId": "group", "matchPresenceData": {"partySize": 5}}
        self.assertEqual(self.tracker._party_info(data), ("group", 5))
        self.assertEqual(self.tracker._party_info({"partyPresenceData": "bad"}), ("", None))

    async def test_replacing_estimates_with_confirmed_stack(self):
        self.tracker._party_history = {"previous": {"at": 1, "groups": [["2", "3"], ["5", "6"]]}}
        roster = await self.update(2, "1")
        players = roster["allies"] + roster["enemies"]
        self.assertEqual(sum("pastGroup" in p for p in players), 4)
        await self.update(5, "1")
        self.assertFalse(any("pastGroup" in p for p in players))
        await self.update(2, "1")
        self.assertEqual(sum("pastGroup" in p for p in players), 4)

    async def test_pregame_full_stack(self):
        self.tracker.current_match_id.return_value = ("PREGAME", "match")
        self.riot.remote_get.return_value = {
            "AllyTeam": {"Players": self.match["Players"][:5]},
            "QueueID": "competitive", "ProvisioningFlow": "Matchmaking",
        }
        self.tracker._apply_presence({"sessionLoopState": "PREGAME", "partySize": 5})
        await self.tracker.refresh_roster()
        self.assertEqual(len(self.marked(self.tracker.state.roster)), 4)
        self.assertFalse(self.tracker.state.roster["rankedFullStack"])

    async def test_changed_party_forgets_old_teammates(self):
        await self.update(3, "1", "2")
        self.riot.local_get.return_value = {"presences": [presence("0", 2, "new"), presence("3", 2, "new")]}
        await self.tracker._read_presence_once()
        self.assertEqual(self.marked(self.tracker.state.roster), {"3"})

    def previous_match(self, *groups):
        players = [{"subject": uid, "partyId": f"group-{i}", "teamId": "Blue" if i == 1 else "Red"}
                   for i, group in enumerate(groups, 1) for uid in group]
        if not any(p["subject"] == "0" for p in players):
            players.append({"subject": "0", "teamId": "Blue"})
        return {"matchInfo": {"matchId": "previous", "isCompleted": True, "gameStartMillis": 1},
                "players": players}

    async def test_old_teammates_return_as_enemy_duo_or_trio(self):
        self.tracker._row_puuid = "0"
        for group in (("5", "6"), ("5", "6", "7")):
            with self.subTest(group=group):
                self.tracker.forget_roster()
                details = self.previous_match(group)
                self.assertTrue(self.tracker.ricorda_gruppi("previous", "0", details))
                roster = await self.update(2, "1")
                self.assertEqual(self.marked(roster), {"1"})
                enemies = roster["enemies"]
                self.assertFalse(any(p["party"] for p in enemies))
                self.assertEqual({p["puuid"]: p["pastGroup"]["size"]
                                  for p in enemies if "pastGroup" in p},
                                 {uid: len(group) for uid in group})

    async def test_former_party_and_split_groups_are_not_marked(self):
        self.tracker._row_puuid = "0"
        self.tracker._compagni = {"5", "6"}
        self.tracker._presence_party = "group"
        details = self.previous_match(("0", "5", "6"), ("1", "7"))
        self.assertTrue(self.tracker.ricorda_gruppi("previous", "0", details))
        roster = await self.update(None)
        for p in roster["allies"] + roster["enemies"]:
            self.assertFalse(p["party"])
            self.assertNotIn("pastGroup", p)

    async def test_enemy_groups_arrive_after_next_roster(self):
        self.tracker._row_puuid = "0"
        self.riot.pd = "offline"
        self.tracker.refresh_stats = AsyncMock()
        self.tracker._save_row_cache = Mock()
        roster = await self.update(1)
        self.riot.remote_get.return_value = self.previous_match(("5", "6"), ("7", "8", "9"))
        self.tracker.push = AsyncMock()
        with patch("bridge.asyncio.sleep", new_callable=AsyncMock):
            await self.tracker._refresh_after_match("0", "previous")
        self.tracker.push.assert_awaited_once()
        await self.tracker.refresh_roster()
        groups = {p["puuid"]: p["pastGroup"] for p in roster["enemies"] if "pastGroup" in p}
        self.assertEqual(set(groups), {"5", "6", "7", "8", "9"})
        self.assertEqual(groups["5"], groups["6"])
        self.assertEqual(groups["7"], groups["8"])
        self.assertEqual(groups["8"], groups["9"])
        self.assertNotEqual(groups["5"]["label"], groups["7"]["label"])
