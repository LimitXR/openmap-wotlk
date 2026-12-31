-- Townsfolk and rare mobs (upstream's Map/Townsfolk.lua): vendors, innkeepers, trainers and the rest, read from Questie's
-- own database while the game runs (Questie-335). Each kind is a set of Points.lua's, off until it's turned on, and all
-- of them are looked up the first time one is. The spirit healers are at the client's own graveyards (Data/Points.lua).

local _, ns = ...
local L = ns.L

local Townsfolk = {}
ns.Townsfolk = Townsfolk

local TRACKING, ICONS = "Interface\\Minimap\\Tracking\\", "Interface\\Icons\\"
local MARKS = "Interface\\AddOns\\OpenMap\\Media\\Marks\\"
local CROWD = 1.3                            -- how near two of a kind are one icon, by its size: a street of smiths is a few
local PER_FRAME = 400                        -- NPCs looked at a frame
local WANDER = 6                             -- past so many places in a zone, it's one who walks about: one icon
local RETRY = 5                              -- seconds between looks while Questie's database loads
local RANKS = { [2] = L["Rare Elite"], [4] = L["Rare"] }

-- each kind: its look, the zoom it shows from (times the whole map), and what picks its NPCs
local KINDS = {
	{ key = "vendor", name = L["Vendors"], flag = "VENDOR", from = 8, look = { texture = MARKS .. "Vendor" } },
	{ key = "ammo", name = L["Ammo"], from = 6, look = { texture = TRACKING .. "Ammunition" },
		items = { 2512, 2515, 3030, 11285, 28053, 28056, 41586, 2516, 2519, 3033, 11284, 28060, 28061, 41584 } },
	{ key = "repair", name = L["Repair"], flag = "REPAIR", from = 6, look = { texture = TRACKING .. "Repair" } },
	{ key = "innkeeper", name = L["Innkeepers"], flag = "INNKEEPER", from = 4, look = { texture = TRACKING .. "Innkeeper" } },
	{ key = "banker", name = L["Bankers"], flag = "BANKER", from = 6, look = { texture = TRACKING .. "Banker" } },
	{ key = "mailbox", name = L["Mailboxes"], from = 6, look = { texture = TRACKING .. "Mailbox" } },
	{ key = "auctioneer", name = L["Auctioneers"], flag = "AUCTIONEER", from = 6, look = { texture = TRACKING .. "Auctioneer" } },
	{ key = "stable", name = L["Stable masters"], flag = "STABLEMASTER", from = 6, look = { texture = TRACKING .. "StableMaster" } },
	{ key = "alchemy", name = L["Alchemy"], trainer = "alchemy", from = 6 },
	{ key = "blacksmithing", name = L["Blacksmithing"], trainer = "blacksmithing", from = 6 },
	{ key = "cooking", name = L["Cooking"], trainer = "cooking", from = 6 },
	{ key = "enchanting", name = L["Enchanting"], trainer = "enchanting", from = 6 },
	{ key = "engineering", name = L["Engineering"], trainer = "engineering", from = 6 },
	{ key = "firstaid", name = L["First Aid"], trainer = "firstaid", from = 6 },
	{ key = "fishing", name = L["Fishing"], trainer = "fishing", from = 6 },
	{ key = "herbalism", name = L["Herbalism"], trainer = "herbalism", from = 6 },
	{ key = "inscription", name = L["Inscription"], trainer = "inscription", from = 6 },
	{ key = "jewelcrafting", name = L["Jewelcrafting"], trainer = "jewelcrafting", from = 6 },
	{ key = "leatherworking", name = L["Leatherworking"], trainer = "leatherworking", from = 6 },
	{ key = "mining", name = L["Mining"], trainer = "mining", from = 6 },
	{ key = "skinning", name = L["Skinning"], trainer = "skinning", from = 6 },
	{ key = "tailoring", name = L["Tailoring"], trainer = "tailoring", from = 6 },
	{ key = "spirit", name = L["Spirit healers"], from = 4.2, own = true, look = { texture = MARKS .. "Spirit", coord = { 14 / 64, 50 / 64, 14 / 64, 50 / 64 } } },
	{ key = "rare", name = L["Rare mobs"], from = 3, anyone = true, look = { texture = MARKS .. "Rare" } },
	{ key = "class", name = L["Class trainers"], trainer = "class", from = 6, look = { texture = TRACKING .. "Class" } },
	{ key = "pet", name = L["Pet trainers"], trainer = "pet", from = 6, look = { texture = ICONS .. "Ability_Hunter_BeastTaming", square = true } },
	{ key = "other", name = L["Other trainers"], trainer = "other", from = 8 },
}
Townsfolk.KINDS = KINDS

-- a trainer's trade from what's under their name, in English; and by the skill's number, as Questie's lists have them
-- (where it has translated the text)
local WORDS = { { "alchem", "alchemy" }, { "blacksmith", "blacksmithing" }, { "armorsmith", "blacksmithing" }, { "weaponsmith", "blacksmithing" },
	{ "swordsmith", "blacksmithing" }, { "axesmith", "blacksmithing" }, { "hammersmith", "blacksmithing" }, { "enchant", "enchanting" },
	{ "engineer", "engineering" }, { "herbal", "herbalism" }, { "inscription", "inscription" }, { "jewelcraft", "jewelcrafting" },
	{ "leatherwork", "leatherworking" }, { "mining", "mining" }, { "miner", "mining" }, { "skinn", "skinning" }, { "tailor", "tailoring" },
	{ "cook", "cooking" }, { "chef", "cooking" }, { "fishing", "fishing" }, { "fisherman", "fishing" }, { "first aid", "firstaid" },
	{ "physician", "firstaid" } }
local SKILLS = { [129] = "firstaid", [164] = "blacksmithing", [165] = "leatherworking", [171] = "alchemy", [182] = "herbalism",
	[185] = "cooking", [186] = "mining", [197] = "tailoring", [202] = "engineering", [333] = "enchanting", [356] = "fishing",
	[393] = "skinning", [755] = "jewelcrafting", [773] = "inscription" }
local CLASSES = { WARRIOR = "warrior", PALADIN = "paladin", HUNTER = "hunter", ROGUE = "rogue", PRIEST = "priest", SHAMAN = "shaman",
	MAGE = "mage", WARLOCK = "warlock", DRUID = "druid", DEATHKNIGHT = "death knight" }

local function Module(name)
	if type(QuestieLoader) ~= "table" then return nil end
	local ok, module = pcall(QuestieLoader.ImportModule, QuestieLoader, name)
	return ok and type(module) == "table" and module or nil
end

local function Data()
	local db, zones = Module("QuestieDB"), Module("ZoneDB")
	if db and zones and db.NPCPointers and db.QueryNPCSingle and db.npcFlags and zones.GetUiMapIdByAreaId then return db, zones end
end

function Townsfolk.IsHere() return ns.Questie.IsLoaded() or type(QuestieLoader) == "table" end

local function Any()
	for _, kind in ipairs(KINDS) do if not kind.own and ns.Get(kind.set.key) then return true end end
	return false
end

-- the place nearest the middle of them all
local function Middle(places)
	local mx, my = 0, 0
	for _, p in ipairs(places) do mx, my = mx + p[1] / #places, my + p[2] / #places end
	local best, near
	for _, p in ipairs(places) do
		local d = (p[1] - mx) ^ 2 + (p[2] - my) ^ 2
		if not near or d < near then best, near = p, d end
	end
	return { best }
end

local files                                  -- the game's number of a zone's map -> its name here
local areas = {}                             -- Questie's area -> the zone here, or false
local function Zone(zones, area)
	if areas[area] == nil then
		local ok, id = pcall(zones.GetUiMapIdByAreaId, zones, area)
		areas[area] = ok and id and files[id] or false
	end
	return areas[area]
end

-- marks for someone at each of their places
local function Place(kind, zones, spawns, info)
	for area, places in pairs(type(spawns) == "table" and spawns or {}) do
		local file = Zone(zones, area)
		if file then
			local on = {}
			for _, p in ipairs(places) do if p[1] and p[1] >= 0 and p[2] then on[#on + 1] = p end end
			if #on > WANDER then on = Middle(on) end
			for _, p in ipairs(on) do
				local x, y = ns.Geometry.FromZone(file, p[1] / 100, p[2] / 100)
				kind.set.marks[#kind.set.marks + 1] = { x = x, y = y, look = kind.set.look, info = info }
			end
		end
	end
end

local state = "none"                         -- "none", "reading" or "read"
function Townsfolk.State() return state end

local function Read(db, zones)
	state = "reading"
	if not files then
		files = {}
		for name, z in pairs(ns.Zones) do files[z[1]] = name end
	end
	local flags, mine = db.npcFlags, UnitFactionGroup("player") == "Horde" and "H" or "A"
	local class, token = UnitClass("player")
	class = { (class or ""):lower(), CLASSES[token] or "" }
	local classes = { unpack(class) }
	for _, name in pairs(CLASSES) do classes[#classes + 1] = name end
	for _, names in ipairs({ LOCALIZED_CLASS_NAMES_MALE or {}, LOCALIZED_CLASS_NAMES_FEMALE or {} }) do
		for t, name in pairs(names) do
			classes[#classes + 1] = name:lower()
			if t == token then class[#class + 1] = name:lower() end
		end
	end

	local sells, taught = {}, {}
	for _, kind in ipairs(KINDS) do
		for _, item in ipairs(kind.items and db.QueryItemSingle and kind.items or {}) do
			local ok, vendors = pcall(db.QueryItemSingle, item, "vendors")
			for _, id in ipairs(ok and type(vendors) == "table" and vendors or {}) do sells[id] = true end
		end
	end
	local global = type(_G.Questie) == "table" and type(_G.Questie.db) == "table" and _G.Questie.db.global
	for skill, list in pairs(type(global) == "table" and type(global.professionTrainers) == "table" and global.professionTrainers or {}) do
		for _, id in pairs(SKILLS[skill] and type(list) == "table" and list or {}) do taught[id] = SKILLS[skill] end
	end
	-- "class" is the player's own; other classes' trainers are nobody's here
	local function Trade(id)
		if taught[id] then return taught[id] end
		local sub = (db.QueryNPCSingle(id, "subName") or ""):lower()
		if sub:find("pet trainer", 1, true) then return "pet" end
		for _, w in ipairs(WORDS) do if sub:find(w[1], 1, true) then return w[2] end end
		for _, name in ipairs(class) do if name ~= "" and sub:find(name, 1, true) then return "class" end end
		for _, name in ipairs(classes) do if name ~= "" and sub:find(name, 1, true) then return nil end end
		return "other"
	end

	local folk = Module("Townsfolk")
	local boxes = folk and folk.GetMailboxes and db.QueryObjectSingle and select(2, pcall(folk.GetMailboxes))
	for _, kind in ipairs(KINDS) do
		if kind.key == "mailbox" then
			for _, id in ipairs(type(boxes) == "table" and boxes or {}) do
				local ok, spawns = pcall(db.QueryObjectSingle, id, "spawns")
				if ok then Place(kind, zones, spawns, { name = MINIMAP_TRACKING_MAILBOX or L["Mailbox"] }) end
			end
		end
	end

	local ids = {}
	for id in pairs(db.NPCPointers) do ids[#ids + 1] = id end
	ns.Slice(ids, PER_FRAME, function(some)
		for _, id in ipairs(some) do
			local bits, rank = db.QueryNPCSingle(id, "npcFlags") or 0, db.QueryNPCSingle(id, "rank") or 0
			local trainer = bit.band(bits, flags.TRAINER) ~= 0 and Trade(id)
			local info, spawns, friend
			local test                               -- (what the game's makers left: "[DND] TAR Pedestal - Gems")
			for _, kind in ipairs(KINDS) do
				local flag = kind.flag and flags[kind.flag]
				if flag and bit.band(bits, flag) ~= 0 or kind.items and sells[id] or kind.trainer and kind.trainer == trainer
					or kind.key == "rare" and RANKS[rank] then
					if not info then
						info = { name = db.QueryNPCSingle(id, "name") or "?", sub = db.QueryNPCSingle(id, "subName"), rank = RANKS[rank],
							lo = db.QueryNPCSingle(id, "minLevel"), hi = db.QueryNPCSingle(id, "maxLevel") }
						spawns = db.QueryNPCSingle(id, "spawns")
						friend = (db.QueryNPCSingle(id, "friendlyToFaction") or ""):find(mine, 1, true)
					end
					if test == nil then test = info.name:find("^%[") and true or false end
					if not test and (kind.anyone or friend) then Place(kind, zones, spawns, info) end
				end
			end
		end
	end, function()
		state = "read"
		ns.Window.Redraw()
	end)
end

local function Start()
	if state ~= "none" or not Any() then return end
	local db, zones = Data()
	if db then Read(db, zones) end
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

-- (Questie takes a while to read its own data after login)
local wait = 0
ns.Window.OnTick(function(dt)
	if state ~= "none" then return end
	wait = wait - dt
	if wait <= 0 then
		wait = RETRY
		Start()
	end
end)
