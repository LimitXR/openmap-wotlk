-- Townsfolk, rare mobs and portals (upstream's Map/Townsfolk.lua, which reads them from Questie): vendors, innkeepers, trainers and the
-- rest. Where they stand is in an addon of its own beside this one, OpenMap_Places, loaded when it's first wanted. Each kind is
-- a set of Points.lua's, most off until they're turned on. The spirit healers are at the client's own graveyards (Data/Points.lua).

local _, ns = ...
local L = ns.L

local Townsfolk = {}
ns.Townsfolk = Townsfolk

local TRACKING, ICONS = "Interface\\Minimap\\Tracking\\", "Interface\\Icons\\"
local MARKS = "Interface\\AddOns\\OpenMap\\Media\\Marks\\"
local RING = { 3 / 64, 61 / 64, 3 / 64, 61 / 64 }      -- (a portal's icon, to its edge)
local CROWD = 1.3                            -- how near two of a kind are one icon, by its size: a street of smiths is a few
local RANKS = { [2] = L["Rare Elite"], [4] = L["Rare"] }

-- each kind: its name in OpenMap_Places, its look and the zoom it shows from (times the whole map); on: to begin with;
-- place: in the menu it's with the places, not the people
local KINDS = {
	{ key = "vendor", name = L["Vendors"], from = 8, look = { texture = MARKS .. "Vendor" } },
	{ key = "ammo", name = L["Ammo"], from = 6, look = { texture = TRACKING .. "Ammunition" } },
	{ key = "repair", name = L["Repair"], from = 6, look = { texture = TRACKING .. "Repair" } },
	{ key = "innkeeper", on = true, name = L["Innkeepers"], from = 4.2, look = { texture = TRACKING .. "Innkeeper" } },
	{ key = "banker", name = L["Bankers"], from = 6, look = { texture = TRACKING .. "Banker" } },
	{ key = "mailbox", on = true, name = L["Mailboxes"], from = 6, look = { texture = TRACKING .. "Mailbox" } },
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
	{ key = "spirit", place = true, name = L["Spirit healers"], from = 4.2, own = true, look = { texture = MARKS .. "Spirit", coord = { 14 / 64, 50 / 64, 14 / 64, 50 / 64 } } },
	{ key = "rare", place = true, name = L["Rare mobs"], from = 4.2, anyone = true, look = { texture = MARKS .. "Rare" } },
	{ key = "portal", place = true, on = true, name = L["Portals"], from = 4.2, look = { texture = MARKS .. "PortalTheramore", coord = RING } },
	{ key = "class", name = L["Class trainers"], from = 6, look = { texture = TRACKING .. "Class" } },
	{ key = "pet", name = L["Pet trainers"], from = 6, look = { texture = ICONS .. "Ability_Hunter_BeastTaming", square = true } },
	{ key = "other", name = L["Other trainers"], from = 8 },
}
Townsfolk.KINDS = KINDS

-- each has the game's icon for a portal there; where it has none, Theramore's, which none here goes to
local GATES = { Stormwind = "Stormwind", Ironforge = "IronForge", Darnassis = "Darnassus", TheExodar = "Exodar", Ogrimmar = "Orgrimmar",
	Undercity = "Undercity", ThunderBluff = "ThunderBluff", SilvermoonCity = "Silvermoon", ShattrathCity = "Shattrath" }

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
				local to = kind.key == "portal" and p[4]
				marks[#marks + 1] = to and { x = p[7] or p[1], y = p[8] or p[2], door = p[7] and { p[1], p[2] }, to = to, ends = p[5] and { p[5], p[6] },
					look = GATES[to] and { texture = MARKS .. "Portal" .. GATES[to], coord = RING } or kind.look,
					info = { name = to == "CavernsOfTime" and L["Caverns of Time"] or ns.Geometry.Name(to) } }
					or { x = p[1], y = p[2], look = kind.look,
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

-- portals: click for where they come out, as a boat's (a city's, all of it)
local function Pass(mark)
	local x, y = unpack(mark.ends or {})
	if not x then
		local x0, y0, x1, y1 = ns.Geometry.Rect(mark.to)
		x, y = (x0 + x1) / 2, (y0 + y1) / 2
	end
	ns.Window.GlideTo(x, y, ns.Window.view:Whole() * ns.Points.GOES)
end

local function PortalTip(pin)
	local lines, many = {}, #pin.marks > 1
	for i, mark in ipairs(pin.marks) do lines[i] = many and mark.info.name or L["Portal to %s"]:format(mark.info.name) end
	local title = many and L["Portals"] or table.remove(lines)
	lines[#lines + 1] = { ns.Look.Keys(many and L["Click: pick one and go to its other end"] or L["Click: go to the other end"]), 0.6, 0.6, 0.6 }
	ns.Look.Tip(pin, "ANCHOR_RIGHT", title, unpack(lines))
end

local function PortalClick(pin)
	if #pin.marks == 1 then return Pass(pin.marks[1]) end
	local items = {}
	for i, mark in ipairs(pin.marks) do items[i] = { mark.info.name, nil, function() Pass(mark) end } end
	ns.Points.Choose(pin, items)
end

-- each trade's own icon in the game
local TRADES = { alchemy = "Trade_Alchemy", blacksmithing = "Trade_BlackSmithing", cooking = "INV_Misc_Food_15", enchanting = "Trade_Engraving",
	engineering = "Trade_Engineering", firstaid = "Spell_Holy_SealOfSacrifice", fishing = "Trade_Fishing", herbalism = "Trade_Herbalism",
	inscription = "INV_Inscription_Tradeskill01", jewelcrafting = "INV_Misc_Gem_01", leatherworking = "Trade_LeatherWorking",
	mining = "Trade_Mining", skinning = "INV_Misc_Pelt_Wolf_01", tailoring = "Trade_Tailoring" }
for _, kind in ipairs(KINDS) do
	kind.look = kind.look or TRADES[kind.key] and { texture = ICONS .. TRADES[kind.key], square = true } or { texture = TRACKING .. "Profession" }
	local key = "folk_" .. kind.key
	ns.NewSetting(key, kind.on or false)
	kind.set = ns.Points.Add({ key = key, name = kind.name, from = kind.from, size = ns.Questie.SIZE, small = true, stack = CROWD, look = kind.look, Tip = kind.key == "portal" and PortalTip or Tip,
		Click = kind.key == "portal" and PortalClick or nil }, true)
	ns.OnSetting(key, Start)
end

for _, kind in ipairs(KINDS) do
	if kind.key == "spirit" then
		local info = { name = L["Spirit healer"] }
		for i, at in ipairs(ns.Graves) do kind.set.marks[i] = { x = at[1], y = at[2], look = kind.look, info = info } end
	end
end

ns.Window.OnOpened(Start)
