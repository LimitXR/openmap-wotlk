-- What's kept between sessions: the settings, for the account, and the window, the last view and what's
-- been explored, for each character.

local _, ns = ...

local DEFAULTS = {
	unexplored = "show",      -- land not explored yet: "show" (as upstream), "dark" or "hide"
	openAt = "player",        -- what the map opens on: "player" or "last"
	terrain = true,           -- the game's terrain, zoomed in
	placeNames = false,       -- the places' names over the terrain and in the cities
	showLevels = true,
	showCoords = true,
	playerArrow = true,
	group = true,             -- the party's and raid's dots
	questie = true,           -- Questie's quests
	questiePlaces = false,    -- ... and the people and things it marks (this map has its own)
	caves = true,             -- caves, zoomed right in on them
	hoverHighlight = true,    -- the zone under the cursor lit, as on the game's own map
	boats = true,
	zeppelins = true,
	flightMasters = true,
	strongholds = false,      -- the towers and camps the sides fight over, out in the world
	fadeMoving = false,       -- the map faint while the player moves
	movingAlpha = 0.5,        -- ... and how much of it there is then
	style = "forever",        -- the interface's: "forever", or "dark" as ElvUI's
	dungeonMap = true,        -- inside one of Classic's or the Burning Crusade's dungeons the map opens on its own (this addon's)
	questLog = true,          -- the quest log beside the map
	locked = false,           -- the window stays where it is
	scale = 1,                -- the window's
	closest = 23,             -- how far in it zooms, in times the whole map
	iconSize = 1,
	gatherSize = 1,           -- GatherMate's icons
	arrowSize = 1,
	questText = 1,            -- the quest log's letters
	railCorner = "bottomright",      -- where the map's buttons are
	railSize = 1,
	menuSize = 1,             -- the settings' window
	minimapButton = true,     -- the button by the minimap that opens it
	mapAddon = "openmap",     -- what the map key opens: "openmap", or "other", the game's map or another addon's
}
local RANGES = { scale = { 0.7, 1.4 }, closest = { 10, 40 }, iconSize = { 0.5, 2 }, gatherSize = { 0.5, 2 }, railSize = { 0.6, 1.6 }, arrowSize = { 0.5, 2 }, questText = { 0.8, 1.6 },
	movingAlpha = { 0.2, 0.9 }, menuSize = { 0.7, 1.3 } }
local CHOICES = {
	unexplored = { dark = true, hide = true, show = true },
	openAt = { player = true, last = true },
	style = { forever = true, dark = true },
	railCorner = { bottomright = true, topright = true, bottomleft = true, topleft = true },
	mapAddon = { openmap = true, other = true },
}

local listeners, loaded = {}, {}
local db = {}
ns.char = { explored = {} }

local function Valid(key, value)
	if CHOICES[key] then return value ~= nil and CHOICES[key][value] or false end
	if RANGES[key] then return ns.IsNumber(value, RANGES[key][1], RANGES[key][2]) end
	return DEFAULTS[key] ~= nil and type(value) == type(DEFAULTS[key])
end

function ns.Get(key)
	if Valid(key, db[key]) then return db[key] end
	return DEFAULTS[key]
end

function ns.Set(key, value)
	if not Valid(key, value) or ns.Get(key) == value then return end
	db[key] = value
	for _, fn in ipairs(listeners[key] or {}) do fn(value) end
end

-- one more setting, on or off
function ns.NewSetting(key, value) DEFAULTS[key] = value end

function ns.Range(key) return RANGES[key][1], RANGES[key][2] end
function ns.Reset(key) ns.Set(key, DEFAULTS[key]) end

-- fn(value) whenever that setting changes
function ns.OnSetting(key, fn)
	listeners[key] = listeners[key] or {}
	table.insert(listeners[key], fn)
end

-- fn() once what's saved has been read
function ns.OnLoaded(fn) loaded[#loaded + 1] = fn end

local function Table(t, key)
	if type(t[key]) ~= "table" then t[key] = {} end
	return t[key]
end

-- a table of that name kept for the account, once it's loaded
function ns.Kept(name) return Table(db, name) end

-- a number within bounds (nan never is)
function ns.IsNumber(v, lo, hi)
	return type(v) == "number" and v >= lo and v <= hi
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("ADDON_LOADED")
frame:SetScript("OnEvent", function(self, _, name)
	if name ~= "OpenMap" then return end
	self:UnregisterEvent("ADDON_LOADED")
	-- (nothing saved: it's the first time. Welcome.lua)
	if type(OpenMapDB) ~= "table" then OpenMapDB = { welcome = { pending = true } } end
	if type(OpenMapCharDB) ~= "table" then OpenMapCharDB = {} end
	db, ns.char = OpenMapDB, OpenMapCharDB
	-- (until 0.3.4 icons were a third larger at the same setting)
	if not db.iconsFrom100 then
		if ns.IsNumber(db.iconSize, 0, 9) then
			db.iconSize = math.max(RANGES.iconSize[1], math.min(RANGES.iconSize[2], db.iconSize / 0.75))
		end
		db.iconsFrom100 = true
	end
	-- (until 0.4.0 GatherMate's were the size of the rest, and a quarter larger at the same setting: one they'd picked stays as large)
	if not db.gatherFrom80 then
		local size = db.gatherSize or not db.gatherSizeApart and db.iconSize
		if ns.IsNumber(size, 0, 9) and size ~= 1 then
			size = math.floor(size / 0.8 * 20 + 0.5) / 20
			db.gatherSize = math.max(RANGES.gatherSize[1], math.min(RANGES.gatherSize[2], size))
		else
			db.gatherSize = nil
		end
		db.gatherFrom80, db.gatherSizeApart = true, nil
	end
	local explored = Table(ns.char, "explored")
	for zone, pieces in pairs(explored) do
		if type(pieces) ~= "table" then explored[zone] = nil end
	end
	local names = Table(Table(db, "names"), GetLocale())
	for file, text in pairs(names) do
		if type(text) ~= "string" then names[file] = nil end
	end
	ns.names = names                -- zone names in the client's language, by GetMapInfo's
	for _, fn in ipairs(loaded) do fn() end
end)
