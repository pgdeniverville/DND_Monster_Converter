# %%
import json
from pathlib import Path
import os

import re

# Recharge (ranges)
def replace_recharge(match):
    val = match.group(1)
    if val is None:
        return "(Recharge 6)"
    return f"(Recharge {val}–6)"


def clean_5etools_text(text):
    # Attack type
    text = re.sub(r"\{@atk mw,rw\}", "Melee or Ranged Weapon Attack:", text)
    text = re.sub(r"\{@atk ms,rs\}", "Melee or Ranged Spell Attack:", text)
    text = re.sub(r"\{@atk mw\}", "Melee Weapon Attack:", text)
    text = re.sub(r"\{@atk rw\}", "Ranged Weapon Attack:", text)
    text = re.sub(r"\{@atkr m\}", "Melee Attack Roll:", text)
    text = re.sub(r"\{@atkr r\}", "Ranged Attack Roll:", text)
    text = re.sub(r"\{@atkr m,r\}", "Melee or Ranged Attack Roll:", text)

    # Hit bonus
    text = re.sub(r"\{@hit ([+-]?\d+)\}", r"+\1", text)

    # Hit label
    text = re.sub(r"\{@h\}", "Hit: ", text)

    # Recharge Ranges
    text = re.sub(r"\{@recharge(?: (\d))?\}", replace_recharge, text)

    # Damage dice
    text = re.sub(r"\{@damage ([^}]+)\}", r"\1", text)
    text = re.sub(r"\{@dice ([^}]+)\}", r"\1", text)

    # Item references: {@item leather armor|phb} → leather armor
    text = re.sub(r"\{@item ([^|}]+)(?:\|[^}]+)?\}", r"\1", text)

    # Variant rules
    text = re.sub(r"\{@variantrule ([^|}]+)(?:\|[^}]+)?\}", r"\1", text)

    # Spells
    text = re.sub(r"\{@spell ([^|}]+)(?:\|[^}]+)?\}", r"\1", text)

    # Reactions
    text = re.sub(r"\{@actTrigger\}", "Trigger: ", text)
    text = re.sub(r"\{@actResponse\}", "\nResponse: ", text)

    # Conditions
    text = re.sub(r"\{@condition ([^|}]+)(?:\|[^}]+)?\}", r"\1", text)

    # Action save header
    text = re.sub(
        r"\{@actSave (\w+)\}",
        lambda m: f"{m.group(1).capitalize()} Saving Throw:",
        text
    )

    # Save failure label
    text = re.sub(r"\{@actSaveFail\}", "Failure:", text)

    # Save Success label
    text = re.sub(r"\{@actSaveSuccess\}", "Success:", text)

    # DC
    text = re.sub(r"\{@dc (\d+)\}", r"DC \1", text)   

    # Normalize spacing
    text = re.sub(r"[ \t]+", " ", text)
    text = text.replace(" ft.,", " ft.,")
    text = text.replace(" ft.", " ft.")

    # Fix dice spacing: (1d6 + 1) → (1d6+1)
    text = re.sub(
        r"\((\d+d\d+(?:\s*\+\s*\d+)?)\)",
        lambda m: f"({m.group(1).replace(' ', '')})",
        text
    )
    return text.strip()

ALIGNMENT_MAP = {
    "C": "Chaotic",
    "N": "Neutral",
    "L": "Lawful",
    "G": "Good",
    "E": "EVil",
    "U": "Unaligned"
}
def parse_alignment(alignment_codes):
    """
    Converts 5etools alignment codes into readable text.
    Example: ["NX","C","G","NY","E"] -> "any non-lawful alignment"
    """
    if "NX" in alignment_codes:
        return "any non-lawful alignment"
    elif len(alignment_codes)>1:
        return " ".join([ALIGNMENT_MAP.get(alignment) for alignment in alignment_codes])
    else:
        return ALIGNMENT_MAP[alignment_codes[0]]
    
    return " ".join(alignment_codes)

def parse_resist(resist: str | dict) -> str:
    if isinstance(resist,str):
        return resist.capitalize()
    elif isinstance(resist,dict):
        if len(resist['resist']) >1:
            return ", ".join([res.capitalize() for res in resist['resist']])+" "+resist['note']
        else:
            return resist['resist'].capitalize()+" "+resist['note']
    else:
        raise TypeError("parse_resist encountered non dict and string.")

SIZE_MAP = {
    "T": "Tiny",
    "S": "Small",
    "M": "Medium",
    "L": "Large",
    "H": "Huge",
    "G": "Gargantuan"
}
def parse_size(size_list) -> str:
    if len(size_list) > 1:
        size = " or ".join(SIZE_MAP.get(size,size) for size in size_list)
    else:
        size = SIZE_MAP.get(size_list[0], size_list[0])
    return size

def parse_gear(gear: str | dict) -> str:
    if isinstance(gear,str):
        return gear.split('|')[0]
    elif isinstance(gear,dict):
        return f'{gear['item'].split('|')[0]} x{gear['quantity']}'
    else:
        raise TypeError('Gear contained non-string or dict!')
        
def parse_spells(spell_list ) -> str:
    if len(spell_list) == 1:
        return clean_5etools_text(spell_list[0])
    elif len(spell_list) > 1:
        return ", ".join([clean_5etools_text(spell) for spell in spell_list])
    else:
        raise ValueError("Empty list!?")
    
def convert_monster(input_path, output_path):
    with open(input_path, "r", encoding="utf-8") as f:
        src = json.load(f)

    # Source
    source_map = {
        "XMM": "Monster Manual 2024"
    }

    # Size
    size = parse_size(src['size'])

    # Type
    tags = None
    if isinstance(src["type"],str):
        creature_type = src["type"].capitalize()
    elif isinstance(src['type'], dict):
        tags = ", ".join(src["type"].get("tags", []))
        creature_type = src["type"]['type'].capitalize()
    else:
        raise TypeError("src[\"type\"] not string or dict")

    #alignment
    alignment = parse_alignment(src.get("alignment", []))

    type_string = f"{size} {creature_type}"
    if tags:
        type_string += f" ({tags}), {alignment}"
    else:
        type_string += f", {alignment}"

    # AC
    ac_entry = src["ac"][0]
    if isinstance(ac_entry,dict):
        ac_value = ac_entry["ac"]
        raw_ac_notes = ", ".join(ac_entry.get("from", []))
        ac_notes = f"({clean_5etools_text(raw_ac_notes)})" if raw_ac_notes else ""
    else:
        ac_value = ac_entry
        ac_notes = ""

    # HP
    hp_value = src["hp"]["average"]
    hp_notes = f"({src['hp']['formula']})"

    # Speed
    speed = []
    for k, v in src["speed"].items():
        speed.append(f"{k} {v} ft.")

    # Abilities
    abilities = {
        "Str": src["str"],
        "Dex": src["dex"],
        "Con": src["con"],
        "Int": src["int"],
        "Wis": src["wis"],
        "Cha": src["cha"]
    }

    # Actions
    action_dict = {"action" : [], "bonus" : [], "reaction" : [], "trait" : [], 'legendary' : []}

    for key in action_dict.keys():
        for action in src.get(key, []):
            action_dict[key].append({
                "Name": clean_5etools_text(action["name"]),
                "Content": clean_5etools_text(" ".join(action["entries"]))
        })

    #Spellcasting

    if 'spellcasting' in src:
        for entry in src['spellcasting']:
            spellcasting_name = entry['name']
            spell_str = clean_5etools_text(entry['headerEntries'][0])
            if 'will' in entry:
                spell_str += '\nAt Will: '+parse_spells(entry['will'])
            if 'daily' in entry:
                for spell_key,val in entry['daily'].items():
                    spell_str+=f"\n{spell_key.rstrip('e')}/day each: {parse_spells(val)}"
            action_dict['action'].append({"Name" : spellcasting_name, "Content" : spell_str}) 

    #skills and saves
    trait_key = {"skill" : [], "save" : []}
    for tkey in trait_key:
        if tkey in src:
            trait_key[tkey] = [
                    {"Name" : key.capitalize(), "Modifier" : val} 
                    for key,val 
                    in src[tkey].items()
                    ]
            
    #senses
    senses = []
    if "senses" in src:
        senses = src['senses']
    senses.append(f"passive Perception {src.get('passive', 10)}")

    #gear
    if "gear" in src:
        if len(src['gear']) > 1:
            gear = "Gear: "+", ".join([parse_gear(eq) for eq in src['gear']])
        else:
            gear = "Gear: " + parse_gear(src['gear'][0])
    else:
        gear = ""


    #Resistances
    if "resist" in src:
        resistance = [parse_resist(res) for res in src['resist']]
    else:
        resistance = []

    #immunities
    if 'immune' in src:
        immune = [parse_resist(imm) for imm in src['immune']]
    else:
        immune = []

    #condition immunities
    if 'conditionImmune' in src:
        condimmune = [parse_resist(imm) for imm in src['conditionImmune']]
    else:
        condimmune = []

    #vulnerabilities
    if 'vulnerable' in src:
        vulnerable = [parse_resist(imm) for imm in src['vulnerable']]
    else:
        vulnerable = []

    # Final object
    result = {
        "Source": source_map.get(src["source"], src["source"]),
        "Type": type_string,
        "HP": {
            "Value": hp_value,
            "Notes": hp_notes
        },
        "AC": {
            "Value": ac_value,
            "Notes": ac_notes
        },
        "InitiativeModifier": (abilities["Dex"] - 10) // 2,
        "InitiativeAdvantage": False,
        "Speed": speed,
        "Abilities": abilities,
        "DamageVulnerabilities": vulnerable,
        "DamageResistances": resistance,
        "DamageImmunities": immune,
        "ConditionImmunities": condimmune,
        "Saves": trait_key["save"],
        "Skills": trait_key["skill"],
        "Senses": senses,
        "Languages": src.get("languages", []),
        "Challenge": src.get("cr", ""),
        "Traits": action_dict['trait'],
        "Actions": action_dict['action'],
        "BonusActions": action_dict['bonus'],
        "Reactions": action_dict['reaction'],
        "LegendaryActions": action_dict['legendary'],
        "MythicActions": [],
        "Description": gear,
        "Player": "",
        "Version": "3.14.0",
        "ImageURL": ""
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    print(f"Converted file written to {output_path}")


if __name__ == "__main__":
    for file in os.listdir('input'):
        convert_str = file
        input_path=os.path.join("input",convert_str)
        output_path=os.path.join("output",convert_str)

        convert_monster(input_path, output_path)
