-- What's kept between sessions: the settings, for the account, and the window, the last view and what's
-- been explored, for each character.

local _, ns = ...

local DEFAULTS = {
	unexplored = "show",      -- land not explored yet: "show" (as upstream), "dark" or "hide"
	openAt = "player",        -- what the map opens on: "player" or "last"
	terrain = true,           -- the game's terrain, zoomed in
	showLevels = true,
	showCoords = true,
	scale = 1,                -- the window's
}
-- mapAddon: what the map key opens where another addon has a map too, "openmap" or "other"; nil: not asked yet
local CHOICES = {
	unexplored = { dark = true, hide = true, show = true },
	openAt = { player = true, last = true },
	mapAddon = { openmap = true, other = true },
	scale = { [0.8] = true, [0.9] = true, [1] = true, [1.1] = true, [1.2] = true },
}

local listeners, loaded = {}, {}
local db = {}
ns.char = { explored = {} }

local function Valid(key, value)
	if CHOICES[key] then return value ~= nil and CHOICES[key][value] or false end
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

-- a number within bounds (nan never is)
function ns.IsNumber(v, lo, hi)
	return type(v) == "number" and v >= lo and v <= hi
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("ADDON_LOADED")
frame:SetScript("OnEvent", function(self, _, name)
	if name ~= "OpenMap" then return end
	self:UnregisterEvent("ADDON_LOADED")
	if type(OpenMapDB) ~= "table" then OpenMapDB = {} end
	if type(OpenMapCharDB) ~= "table" then OpenMapCharDB = {} end
	db, ns.char = OpenMapDB, OpenMapCharDB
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
