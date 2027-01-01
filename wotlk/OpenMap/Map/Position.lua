-- Where the player and their group are, and the zones' names. The client only answers for the map that's
-- selected, which Blizzard's map and other addons share: this is the one file that selects another. It never
-- does while Blizzard's map is open, and puts the old one back, but for one case: when the player enters
-- a zone, its map stays selected, as when the game's own map is opened there.

local _, ns = ...

local Position = {}
ns.Position = Position

local SWITCH_EVERY = 1       -- seconds between looks for the player that have to select another map
local CONTINENTS = { 1, 2, 3, 4 }  -- Kalimdor, the Eastern Kingdoms, Outland and Northrend, in the client's order

local index = {}             -- map name -> its continent and its place in the client's list
local home                   -- the map of where the player is
local stale = true           -- ... which has to be looked up again
local switched = -SWITCH_EVERY

function Position.CanSelect() return not WorldMapFrame:IsShown() end
-- the player's own zone, which tells the game's quest tracker to draw itself again
function Position.Home() if Position.CanSelect() then SetMapToCurrentZone() end end

local function Selected()
	return { c = GetCurrentMapContinent(), z = GetCurrentMapZone(), level = GetCurrentMapDungeonLevel(), name = GetMapInfo() }
end

local function Restore(was)
	SetMapZoom(was.c, was.z > 0 and was.z or nil)
	if GetMapInfo() ~= was.name then SetMapToCurrentZone() end      -- (an instance's map has no place in the list)
	if was.level > 0 and GetCurrentMapDungeonLevel() ~= was.level then SetDungeonMapLevel(was.level) end
end

-- fn() with the selection as it is; whatever fn selects is undone, even if it fails
local function Kept(fn)
	local was = Selected()
	local ok, err = pcall(fn)
	Restore(was)
	if not ok then geterrorhandler()(err) end
end

-- a unit on the selected map, or nil; get: what's asked of the client instead (their corpse)
local function Look(unit, get)
	local mx, my = (get or GetPlayerMapPosition)(unit)
	if not mx or (mx == 0 and my == 0) then return nil end
	return ns.Geometry.FromZone(GetMapInfo(), mx, my, GetCurrentMapDungeonLevel())
end

-- the map of where the player is (GetMapInfo's name); nil until it can be looked up
function Position.Home()
	if stale and Position.CanSelect() then
		SetMapToCurrentZone()
		home = GetMapInfo()
		stale = false
		if home and GetCurrentMapZone() > 0 then index[home] = { GetCurrentMapContinent(), GetCurrentMapZone() } end
	end
	return home
end

-- true where the stitched map shows the player: any of the continents, not in an instance
function Position.InWorld()
	return not IsInInstance() and ns.Geometry.Rect(Position.Home()) ~= nil
end

-- where the player is and which way they face (0 north, counterclockwise), or nil. now: whatever it takes
function Position.Player(now)
	if not Position.InWorld() then return nil end
	local x, y = Look("player")
	if not x and Position.CanSelect() and (now or GetTime() - switched >= SWITCH_EVERY) then
		switched = GetTime()
		Kept(function()
			SetMapToCurrentZone()
			x, y = Look("player")
		end)
	end
	if not x then return nil end
	return x, y, GetPlayerFacing() or 0
end

local function Members()
	local out, raid = {}, GetNumRaidMembers()
	for i = 1, raid > 0 and raid or GetNumPartyMembers() do
		local unit = (raid > 0 and "raid" or "party") .. i
		if UnitExists(unit) and UnitIsConnected(unit) and not UnitIsUnit(unit, "player") then out[#out + 1] = unit end
	end
	return out
end

local inst = {}              -- the last one looked up
local function Instance(file, name, kind)
	local any
	for id, d in pairs(ns.Dungeons) do
		if file and d.file == file then
			-- (the Argent Coliseum's map is a dungeon's and a raid's)
			if (d.raid or false) == (kind == "raid") then return id end
			any = id
		end
	end
	if any then return any end
	for id, d in pairs(ns.Dungeons) do
		if name and (d.name == name or (GetLFGDungeonInfo(d.parts[1][1])) == name) then return id end
	end
end

-- the instance the player is in, by Dungeons.lua's number, or nil: by its map, where the client has one, else by name
function Position.Dungeon()
	local inside, kind = IsInInstance()
	if not inside or (kind ~= "party" and kind ~= "raid") then return nil end
	local file, name = Position.Home(), (GetInstanceInfo())
	-- (asked in every frame while its map is open)
	if inst.file == file and inst.name == name and inst.kind == kind then return inst.id end
	inst.file, inst.name, inst.kind = file, name, kind
	inst.id = Instance(file, name, kind)
	return inst.id
end

-- inside a dungeon or raid the client has a map of: the floor the player is on (its picture's number) and where on it
-- they and their group are, { unit = { x, y } } from 0 to 1. again: selects their floor anew, as they may have left it
-- (floors: it has more than one; where it hasn't, only if another map has been selected: selecting one makes the whole
-- interface look at its quests again, which is felt)
local seen                   -- the floor selected at the last look
function Position.Inside(again, floors)
	if again and Position.CanSelect() and (floors or GetMapInfo() ~= home) then SetMapToCurrentZone() end
	seen = nil
	if not home or GetMapInfo() ~= home then return nil end
	local floor, places = GetCurrentMapDungeonLevel(), {}
	seen = floor
	if DungeonUsesTerrainMap() then floor = floor - 1 end
	local units = Members()
	units[#units + 1] = "player"
	for _, unit in ipairs(units) do
		local x, y = GetPlayerMapPosition(unit)
		if x and (x ~= 0 or y ~= 0) then places[unit] = { x, y } end
	end
	return floor, places
end

-- where the player is on that floor now, cheap enough for every frame; nil if another map has been selected since
function Position.Step()
	if not seen or GetMapInfo() ~= home or GetCurrentMapDungeonLevel() ~= seen then return nil end
	local x, y = GetPlayerMapPosition("player")
	if x and (x ~= 0 or y ~= 0) then return x, y end
end

local on, lost = {}, {}      -- unit -> the continent it was last found on; and looks to leave it out of, found on none (in an instance)
local LEAVE = 4
function Position.Anew() on, lost = {}, {} end

-- looks for units on a continent; those not there stay in the list
local function LookOn(c, units, found)
	SetMapZoom(c)
	for i = #units, 1, -1 do
		local unit = units[i]
		local x, y = Look(unit)
		if x then
			found[unit], on[unit] = { x, y }, c
			table.remove(units, i)
		end
	end
end

-- the group's places on the map: { unit = { x, y } }, and the units it has. far: also those who aren't on the
-- selected map, which takes selecting others
function Position.Group(far)
	local found, units, missing = {}, Members(), {}
	for _, unit in ipairs(units) do
		local x, y = Look(unit)
		if x then
			found[unit] = { x, y }
		elseif far and (lost[unit] or 0) > 0 then
			lost[unit] = lost[unit] - 1
		else
			missing[#missing + 1] = unit
		end
	end
	if far and #missing > 0 and Position.CanSelect() then
		-- (each map selected makes the whole interface look at it: where they were the last time first, and no more than it takes)
		Kept(function()
			local first = {}
			for _, unit in ipairs(missing) do if on[unit] then first[on[unit]] = true end end
			for c in pairs(first) do LookOn(c, missing, found) end
			for _, c in ipairs(CONTINENTS) do
				if #missing > 0 and not first[c] then LookOn(c, missing, found) end
			end
		end)
		for _, unit in ipairs(missing) do lost[unit], on[unit] = LEAVE, nil end
	end
	return found, units
end

-- where the player's body lies, while they're a ghost, or nil: on the selected map, else on a continent's
function Position.Corpse()
	if not UnitIsGhost("player") then return nil end
	local x, y = Look(nil, GetCorpseMapPosition)
	if not x and Position.CanSelect() then
		Kept(function()
			for _, c in ipairs(CONTINENTS) do
				if not x then
					SetMapZoom(c)
					x, y = Look(nil, GetCorpseMapPosition)
				end
			end
		end)
	end
	return x, y
end

-- fn(name) with each zone's map selected in turn, a couple a frame, learning their names; then done().
-- known(name): one whose name is known already has nothing more to tell, so it isn't selected
function Position.Scan(fn, done, known)
	local list, files = {}, {}
	for file, text in pairs(ns.names) do files[text] = files[text] == nil and file or false end      -- (false: of more than one)
	for _, c in ipairs(CONTINENTS) do
		for z, text in ipairs({ GetMapZones(c) }) do
			local file = files[text]
			if known and file and known(file) then index[file] = { c, z } else list[#list + 1] = { c, z, text } end
		end
	end
	ns.Slice(list, 2, function(items)
		Kept(function()
			for _, item in ipairs(items) do
				SetMapZoom(item[1], item[2])
				local name = GetMapInfo()
				if name and ns.Zones[name] then
					index[name] = { item[1], item[2] }
					ns.names[name] = item[3]
					fn(name)
				end
			end
		end)
	end, done, Position.CanSelect)
end

-- fn() with a zone's map selected; false if that can't be done now
function Position.On(name, fn)
	-- (what the client says of a map is from when it was selected: the player's own is selected anew)
	if name == home and GetMapInfo() == name and Position.CanSelect() then SetMapToCurrentZone() end
	if GetMapInfo() == name then
		fn()
		return true
	end
	local at = index[name]
	if not at or not Position.CanSelect() then return false end
	Kept(function()
		SetMapZoom(at[1], at[2])
		if GetMapInfo() == name then fn() end
	end)
	return true
end

-- fn(map's name, floor) with each of those maps selected in turn, by WorldMapArea's numbers ({ [number] = true }), for the
-- quests' places on them; false if that can't be done now
function Position.OnMaps(ids, fn)
	if not Position.CanSelect() then return false end
	Kept(function()
		for id in pairs(ids) do
			SetMapByID(id)
			fn(GetMapInfo(), GetCurrentMapDungeonLevel())
		end
	end)
	-- (the client's list of them is the selected map's: the game's tracker goes by it)
	QuestMapUpdateAllQuests()
	QuestPOIUpdateIcons()
	return true
end

local moved = {}
-- fn() when the player may be on another map
function Position.OnMoved(fn) moved[#moved + 1] = fn end

-- logging in, the client may not know the map yet: asked again a few times
local RETRY, TRIES = 1, 10
local retry = CreateFrame("Frame")
retry:Hide()
local wait, tries = 0, 0

local function FindHome()
	stale = true
	Position.Home()
	for _, fn in ipairs(moved) do fn() end
	if not home and not stale and tries < TRIES then
		wait, tries = RETRY, tries + 1
		retry:Show()
	else
		retry:Hide()
	end
end
retry:SetScript("OnUpdate", function(_, dt)
	wait = wait - dt
	if wait <= 0 and Position.CanSelect() then FindHome() end
end)

local function Moved()
	tries = 0
	FindHome()
end

local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_ENTERING_WORLD")
events:RegisterEvent("ZONE_CHANGED_NEW_AREA")
events:SetScript("OnEvent", Moved)
WorldMapFrame:HookScript("OnHide", function() if stale then Moved() end end)
