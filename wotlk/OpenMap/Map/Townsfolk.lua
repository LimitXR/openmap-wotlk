-- Townsfolk and rare mobs (upstream's Map/Townsfolk.lua, which reads them from Questie): vendors, innkeepers, trainers and the
-- rest. Where they stand is in an addon of its own beside this one, OpenMap_Places, loaded when it's first wanted. Each kind is
-- a set of Points.lua's, off until it's turned on. The spirit healers are at the client's own graveyards (Data/Points.lua).

local _, ns = ...
local L = ns.L

local Townsfolk = {}
ns.Townsfolk = Townsfolk

local TRACKING, ICONS = "Interface\\Minimap\\Tracking\\", "Interface\\Icons\\"
local MARKS = "Interface\\AddOns\\OpenMap\\Media\\Marks\\"
local CROWD = 1.3                            -- how near two of a kind are one icon, by its size: a street of smiths is a few
local RANKS = { [2] = L["Rare Elite"], [4] = L["Rare"] }

-- each kind: its name in OpenMap_Places, its look and the zoom it shows from (times the whole map)
local KINDS = {
	{ key = "vendor", name = L["Vendors"], from = 8, look = { texture = MARKS .. "Vendor" } },
	{ key = "ammo", name = L["Ammo"], from = 6, look = { texture = TRACKING .. "Ammunition" } },
	{ key = "repair", name = L["Repair"], from = 6, look = { texture = TRACKING .. "Repair" } },
	{ key = "innkeeper", name = L["Innkeepers"], from = 4.2, look = { texture = TRACKING .. "Innkeeper" } },
	{ key = "banker", name = L["Bankers"], from = 6, look = { texture = TRACKING .. "Banker" } },
	{ key = "mailbox", name = L["Mailboxes"], from = 6, look = { texture = TRACKING .. "Mailbox" } },
	{ key = "auctioneer", name = L["Auctioneers"], from = 6, look = { texture = TRACKING .. "Auctioneer" } },
	{ key = "stable", name = L["Stable masters"], from = 6, look = { texture = TRACKING .. "StableMaster" } },
	{ key = "alchemy", name = L["Alchemy"], from = 6 },
	{ key = "blacksmithing", name = L["Blacksmithing"], from = 6 },
	{ key = "cooking", name = L["Cooking"], from = 6 },
	{ key = "enchanting", name = L["Enchanting"], from = 6 },
	{ key = "engineering", name = L["Engineering"], from = 6 },
	{ key = "firstaid", name = L["First Aid"], from = 6 },
	{ key = "fishing", name = L["Fishing"], from = 6 },
	{ key = "herbalism", name = L["Herbalism"], from = 6 },
	{ key = "inscription", name = L["Inscription"], from = 6 },
	{ key = "jewelcrafting", name = L["Jewelcrafting"], from = 6 },
	{ key = "leatherworking", name = L["Leatherworking"], from = 6 },
	{ key = "mining", name = L["Mining"], from = 6 },
	{ key = "skinning", name = L["Skinning"], from = 6 },
	{ key = "tailoring", name = L["Tailoring"], from = 6 },
	{ key = "spirit", name = L["Spirit healers"], from = 4.2, own = true, look = { texture = MARKS .. "Spirit", coord = { 14 / 64, 50 / 64, 14 / 64, 50 / 64 } } },
	{ key = "rare", name = L["Rare mobs"], from = 4.2, anyone = true, look = { texture = MARKS .. "Rare" } },
	{ key = "class", name = L["Class trainers"], from = 6, look = { texture = TRACKING .. "Class" } },
	{ key = "pet", name = L["Pet trainers"], from = 6, look = { texture = ICONS .. "Ability_Hunter_BeastTaming", square = true } },
	{ key = "other", name = L["Other trainers"], from = 8 },
}
Townsfolk.KINDS = KINDS

local PLACES = "OpenMap_Places"
local CLASSES = { WARRIOR = "Warrior", PALADIN = "Paladin", HUNTER = "Hunter", ROGUE = "Rogue", PRIEST = "Priest", SHAMAN = "Shaman",
	MAGE = "Mage", WARLOCK = "Warlock", DRUID = "Druid", DEATHKNIGHT = "Death Knight" }

-- whether that addon is there to be read
function Townsfolk.IsHere()
	local name, _, _, enabled = GetAddOnInfo(PLACES)
	return IsAddOnLoaded(PLACES) or name and enabled and true or false
end

local state = "none"                         -- "none", "read" or "missing"
function Townsfolk.State() return state end

local function Read(all)
	local mine = UnitFactionGroup("player") == "Horde" and "H" or "A"
	local _, class = UnitClass("player")
	for _, kind in ipairs(KINDS) do
		local marks = kind.set.marks
		-- (another class's trainers are nobody's here)
		for _, p in ipairs(not kind.own and all[kind.key == "class" and "class " .. (CLASSES[class] or "") or kind.key] or {}) do
			if not p[3] or kind.anyone or p[3]:find(mine, 1, true) then
				marks[#marks + 1] = { x = p[1], y = p[2], look = kind.look,
					info = { name = p[4] or L["Mailbox"], sub = p[5], lo = p[6], hi = p[7], rank = RANKS[p[8]] } }
			end
		end
	end
end

-- the first time one of its kinds is wanted
local function Start()
	if state ~= "none" then return end
	local any
	for _, kind in ipairs(KINDS) do any = any or not kind.own and ns.Get(kind.set.key) end
	if not any then return end
	if not IsAddOnLoaded(PLACES) then LoadAddOn(PLACES) end
	state = type(OpenMap_Places) == "table" and "read" or "missing"
	if state == "read" then
		Read(OpenMap_Places)
		OpenMap_Places = nil                 -- (it's all in the sets now)
		ns.Window.Redraw()
	end
end

local function Tip(pin)
	if #pin.marks > 1 then
		local lines, seen = {}, {}
		for _, mark in ipairs(pin.marks) do
			local info = mark.info
			local line = info.name .. (info.sub and info.sub ~= "" and "  |cffb0b0b0" .. info.sub .. "|r" or "")
			if not seen[line] then
				seen[line] = true
				lines[#lines + 1] = line
			end
		end
		if #lines > 1 then return ns.Look.Tip(pin, "ANCHOR_RIGHT", pin.set.name, unpack(lines, 1, 12)) end
	end
	local info = pin.marks[1].info
	local lo, hi = info.lo or 0, info.hi or 0
	local level = hi > 0 and ("%s %s"):format(LEVEL, lo == hi and hi or lo .. "-" .. hi) or ""
	if info.rank then level = level .. "  " .. info.rank end
	ns.Look.Tip(pin, "ANCHOR_RIGHT", info.name, info.sub and info.sub ~= "" and info.sub or false, level ~= "" and { level, 0.8, 0.8, 0.8 } or false)
end

-- each trade's own icon in the game
local TRADES = { alchemy = "Trade_Alchemy", blacksmithing = "Trade_BlackSmithing", cooking = "INV_Misc_Food_15", enchanting = "Trade_Engraving",
	engineering = "Trade_Engineering", firstaid = "Spell_Holy_SealOfSacrifice", fishing = "Trade_Fishing", herbalism = "Trade_Herbalism",
	inscription = "INV_Inscription_Tradeskill01", jewelcrafting = "INV_Misc_Gem_01", leatherworking = "Trade_LeatherWorking",
	mining = "Trade_Mining", skinning = "INV_Misc_Pelt_Wolf_01", tailoring = "Trade_Tailoring" }
for _, kind in ipairs(KINDS) do
	kind.look = kind.look or TRADES[kind.key] and { texture = ICONS .. TRADES[kind.key], square = true } or { texture = TRACKING .. "Profession" }
	local key = "folk_" .. kind.key
	ns.NewSetting(key, false)
	kind.set = ns.Points.Add({ key = key, name = kind.name, from = kind.from, size = ns.Questie.SIZE, small = true, stack = CROWD, look = kind.look, Tip = Tip }, true)
	ns.OnSetting(key, Start)
end

for _, kind in ipairs(KINDS) do
	if kind.key == "spirit" then
		local info = { name = L["Spirit healer"] }
		for i, at in ipairs(ns.Graves) do kind.set.marks[i] = { x = at[1], y = at[2], look = kind.look, info = info } end
	end
end

ns.Window.OnOpened(Start)
