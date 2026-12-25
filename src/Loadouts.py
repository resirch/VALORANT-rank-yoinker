import time
import requests
from colr import color
from src.constants import sockets, hide_names
import json


class Loadouts:
    def __init__(self, Requests, log, colors, Server, current_map, config=None):

        self.Requests = Requests
        self.log = log
        self.colors = colors
        self.Server = Server
        self.current_map = current_map
        self.config = config

    def get_match_loadouts(self, match_id, players, weaponChoose, valoApiSkins, names, state="game"):
        playersBackup = players
        weaponLists = {}
        valApiWeapons = requests.get(
            "https://valorant-api.com/v1/weapons").json()
        # Several megabytes: parse it once, not for every player.
        valoApiSkins = valoApiSkins.json()
        if state == "game":
            team_id = "Blue"
            PlayerInventorys = self.Requests.fetch(
                "glz", f"/core-game/v1/matches/{match_id}/loadouts", "get")
        elif state == "pregame":
            pregame_stats = players
            players = players["AllyTeam"]["Players"]
            team_id = pregame_stats['Teams'][0]['TeamID']
            PlayerInventorys = self.Requests.fetch(
                "glz", f"/pregame/v1/matches/{match_id}/loadouts", "get")

        # subject (player UUID) -> loadout lookup
        loadout_by_subject = {}
        for loadout_entry in PlayerInventorys["Loadouts"]:
            subj = loadout_entry.get("Subject", "").lower()
            char_id = loadout_entry.get("CharacterID", "")
            if subj and char_id:
                loadout_by_subject[subj] = loadout_entry["Loadout"] if state == "game" else loadout_entry

        for player in players:
            subj = player.get("Subject", "").lower()
            inv = loadout_by_subject.get(subj)
            if inv is None:
                continue
            for weapon in valApiWeapons["data"]:
                if weapon["displayName"].lower() == weaponChoose.lower():
                    skin_id = \
                        inv["Items"][weapon["uuid"].lower()]["Sockets"]["bcef87d6-209b-46c6-8b19-fbe40bd95abc"]["Item"][
                            "ID"]
                    if "data" not in valoApiSkins:
                        self.log("Skins API response missing 'data'.")
                        return None

                    for skin in valoApiSkins["data"]:
                        if skin_id.lower() == skin["uuid"].lower():
                            rgb_color = self.colors.get_rgb_color_from_skin(
                                skin["uuid"].lower(), valoApiSkins)
                            display_name = skin.get("displayName", "")

                            truncate_skins = True
                            if self.config and hasattr(self.config, 'get_feature_flag'):
                                truncate_skins = self.config.get_feature_flag("truncate_skins")

                            if truncate_skins:
                                for weapon_obj in valApiWeapons["data"]:
                                    weapon_name = weapon_obj.get("displayName", "")
                                    if weapon_name and display_name.lower().endswith(" " + weapon_name.lower()):
                                        display_name = display_name[: -len(weapon_name)].rstrip()
                                        break
                                tokens = display_name.split()
                                if tokens:
                                    first_word = tokens[0]
                                    numeric_tokens = [t for t in tokens if any(ch.isdigit() for ch in t)]
                                    if numeric_tokens:
                                        short_name = f"{first_word} {numeric_tokens[-1]}"
                                    else:
                                        short_name = first_word
                                else:
                                    short_name = display_name
                            else:
                                short_name = display_name
                            weaponLists.update({player["Subject"]: color(short_name, fore=rgb_color)})
                            # else:
                            #     weaponLists.update({player["Subject"]: color(skin["Name"], fore=rgb_color)})
        final_json = self.convertLoadoutToJsonArray(
            PlayerInventorys, playersBackup, state, names)
        # self.log(f"json for website: {final_json}")
        self.Server.send_payload("matchLoadout", final_json)
        return [weaponLists, final_json]

    # this will convert valorant loadouts to json with player names
    def convertLoadoutToJsonArray(self, PlayerInventorys, players, state, names):
        # get agent dict from main in future
        # names = self.namesClass.get_names_from_puuids(players)
        valoApiSprays = requests.get("https://valorant-api.com/v1/sprays").json()
        valoApiWeapons = requests.get("https://valorant-api.com/v1/weapons").json()
        valoApiBuddies = requests.get("https://valorant-api.com/v1/buddies").json()
        valoApiAgents = requests.get("https://valorant-api.com/v1/agents").json()
        valoApiTitles = requests.get(
            "https://valorant-api.com/v1/playertitles").json()
        valoApiPlayerCards = requests.get(
            "https://valorant-api.com/v1/playercards").json()

        final_final_json = {"Players": {},
                            "time": int(time.time()),
                            "map": self.current_map}

        final_json = final_final_json["Players"]
        if state == "game":
            PlayerInventorys = PlayerInventorys["Loadouts"]

            # subject (player UUID) -> loadout lookup
            loadout_by_subject = {}
            for entry in PlayerInventorys:
                subj = entry.get("Subject", "").lower()
                char_id = entry.get("CharacterID", "")
                if subj and char_id:
                    loadout_by_subject[subj] = entry["Loadout"]

            for player in players:
                subject = player["Subject"]
                subj = subject.lower()
                loadout_entry = loadout_by_subject.get(subj)

                final_json.update(
                    {
                        subject: {}
                    }
                )

                if loadout_entry is None:
                    continue

                PlayerInventory = loadout_entry

                if hide_names:
                    for agent in valoApiAgents["data"]:
                        if agent["uuid"] == player["CharacterID"]:
                            final_json[subject].update(
                                {"Name": agent["displayName"]})
                else:
                    final_json[subject].update({"Name": names[subject]})

                final_json[subject].update({"Team": player["TeamID"]})

                final_json[subject].update({"Sprays": {}})

                final_json[subject].update(
                    {"Level": player["PlayerIdentity"]["AccountLevel"]})

                for title in valoApiTitles["data"]:
                    if title["uuid"] == player["PlayerIdentity"]["PlayerTitleID"]:
                        final_json[subject].update(
                            {"Title": title["titleText"]})

                for PCard in valoApiPlayerCards["data"]:
                    if PCard["uuid"] == player["PlayerIdentity"]["PlayerCardID"]:
                        final_json[subject].update(
                            {"PlayerCard": PCard["largeArt"]})

                for agent in valoApiAgents["data"]:
                    if agent["uuid"] == player["CharacterID"]:
                        final_json[subject].update(
                            {"AgentArtworkName": agent["displayName"] + "Artwork"})
                        final_json[subject].update(
                            {"Agent": agent["displayIcon"]})

                spray_selections = [
                    s for s in PlayerInventory.get("Expressions", {}).get("AESSelections", [])
                    if s.get("TypeID") == "d5f120f8-ff8c-4aac-92ea-f2b5acbe9475"
                ]
                for j, spray in enumerate(spray_selections):
                    final_json[subject]["Sprays"].update({j: {}})
                    for sprayValApi in valoApiSprays["data"]:
                        if spray["AssetID"].lower() == sprayValApi["uuid"].lower():
                            final_json[subject]["Sprays"][j].update({
                                "displayName": sprayValApi["displayName"],
                                "displayIcon": sprayValApi["displayIcon"],
                                "fullTransparentIcon": sprayValApi["fullTransparentIcon"]
                            })

                final_json[subject].update({"Weapons": {}})

                for skin in PlayerInventory["Items"]:

                    final_json[subject]["Weapons"].update({skin: {}})

                    for socket in PlayerInventory["Items"][skin]["Sockets"]:
                        for var_socket in sockets:
                            if socket == sockets[var_socket]:
                                final_json[subject]["Weapons"][skin].update(
                                    {
                                        var_socket: PlayerInventory["Items"][skin]["Sockets"][socket]["Item"]["ID"]
                                    }
                                )

                    for socket in PlayerInventory["Items"][skin]["Sockets"]:
                        if sockets["skin_buddy"] == socket:
                            for buddy in valoApiBuddies["data"]:
                                if buddy["uuid"] == PlayerInventory["Items"][skin]["Sockets"][socket]["Item"]["ID"]:
                                    final_json[subject]["Weapons"][skin].update(
                                        {
                                            "buddy_displayIcon": buddy["displayIcon"]
                                        }
                                    )

                    for weapon in valoApiWeapons["data"]:
                        if skin == weapon["uuid"]:
                            final_json[subject]["Weapons"][skin].update(
                                {
                                    "weapon": weapon["displayName"]
                                }
                            )
                            for skinValApi in weapon["skins"]:
                                if skinValApi["uuid"] == PlayerInventory["Items"][skin]["Sockets"][sockets["skin"]]["Item"]["ID"]:
                                    skin_name = skinValApi["displayName"]
                                    weapon_name = weapon["displayName"]

                                    truncate_skins = True
                                    if self.config and hasattr(self.config, 'get_feature_flag'):
                                        truncate_skins = self.config.get_feature_flag("truncate_skins")

                                    if truncate_skins:
                                        if skin_name.lower().endswith(" " + weapon_name.lower()):
                                            skin_name = skin_name[: -len(weapon_name)].rstrip()
                                        tokens = skin_name.split()
                                        if tokens:
                                            first_word = tokens[0]
                                            numeric_tokens = [t for t in tokens if any(ch.isdigit() for ch in t)]
                                            if numeric_tokens:
                                                skin_name_short = f"{first_word} {numeric_tokens[-1]}"
                                            else:
                                                skin_name_short = first_word
                                        else:
                                            skin_name_short = skin_name
                                    else:
                                        skin_name_short = skin_name
                                    final_json[subject]["Weapons"][skin].update(
                                        {
                                            "skinDisplayName": skin_name_short
                                        }
                                    )
                                    for chroma in skinValApi["chromas"]:
                                        if chroma["uuid"] == PlayerInventory["Items"][skin]["Sockets"][sockets["skin_chroma"]]["Item"]["ID"]:
                                            if chroma["displayIcon"] != None:
                                                final_json[subject]["Weapons"][skin].update(
                                                    {
                                                        "skinDisplayIcon": chroma["displayIcon"]
                                                    }
                                                )
                                            elif chroma["fullRender"] != None:
                                                final_json[subject]["Weapons"][skin].update(
                                                    {
                                                        "skinDisplayIcon": chroma["fullRender"]
                                                    }
                                                )
                                            elif skinValApi["displayIcon"] != None:
                                                final_json[subject]["Weapons"][skin].update(
                                                    {
                                                        "skinDisplayIcon": skinValApi["displayIcon"]
                                                    }
                                                )
                                            else:
                                                final_json[subject]["Weapons"][skin].update(
                                                    {
                                                        "skinDisplayIcon": skinValApi["levels"][0]["displayIcon"]
                                                    }
                                                )
                                    if skinValApi["displayName"].startswith("Standard") or skinValApi["displayName"].startswith("Melee"):
                                        final_json[subject]["Weapons"][skin]["skinDisplayIcon"] = weapon["displayIcon"]

        return final_final_json
