-- Plays with the addon on the stand-in client (client.lua), as test_play.py asks: every error is kept, once, with the last things
-- done before it. It's run after client.lua and before the addon.

local P = { seen = {}, list = {}, done = 0, files = {}, kinds = {} }
T.play = P
local trail = {}

local function Bad(err)
	err = tostring(err)
	local key = err:gsub("%-?%d+%.%d+", "N")
	if P.seen[key] then return end
	P.seen[key] = true
	P.list[#P.list + 1] = err .. "\n  after: " .. table.concat(trail, " > ") .. debug.traceback("", 2):sub(1, 1200)
end
function P.Do(what, fn, ...)
	trail[#trail + 1] = what
	if #trail > 12 then table.remove(trail, 1) end
	P.done = P.done + 1
	local kind = what:match("^%a+")
	P.kinds[kind] = (P.kinds[kind] or 0) + 1
	local a = { n = select("#", ...), ... }
	xpcall(function() fn(unpack(a, 1, a.n)) end, Bad)
	for i = #T.errors, 1, -1 do
		Bad("caught: " .. tostring(T.errors[i]))
		T.errors[i] = nil
	end
end

--------------------------------------------------------------------------------
-- what the client is strict about, or would draw wrong without a word
--------------------------------------------------------------------------------
local Widget = getmetatable(UIParent)
local function Number(what, v)
	if type(v) ~= "number" or v ~= v or v >= 1e7 or v <= -1e7 then error(what .. " given " .. tostring(v), 3) end
end
local function Strict(name, check)
	local old = rawget(Widget, name)
	rawset(Widget, name, function(self, ...)
		check(self, ...)
		return old(self, ...)
	end)
end
for _, name in ipairs({ "SetWidth", "SetHeight", "SetValue", "SetVerticalScroll" }) do Strict(name, function(_, v) Number(name, v) end) end
Strict("SetAlpha", function(_, v)
	Number("SetAlpha", v)
	if v < -0.001 or v > 1.001 then error("SetAlpha given " .. v, 3) end
end)
Strict("SetScale", function(_, v)
	Number("SetScale", v)
	if v <= 0 then error("SetScale given " .. v, 3) end
end)
Strict("SetVertexColor", function(_, ...) for i = 1, 3 do Number("SetVertexColor", (select(i, ...))) end end)
Strict("SetTexCoord", function(_, ...)
	local n = select("#", ...)
	if n ~= 4 and n ~= 8 then error("SetTexCoord given " .. n, 3) end
	for i = 1, n do
		local v = select(i, ...)
		Number("SetTexCoord", v)
		if math.abs(v) > 1e4 then error("SetTexCoord given " .. v, 3) end
	end
end)
local POINTS = {}
for p in ("TOPLEFT TOP TOPRIGHT LEFT CENTER RIGHT BOTTOMLEFT BOTTOM BOTTOMRIGHT"):gmatch("%S+") do POINTS[p] = true end
Strict("SetPoint", function(self, point, ...)
	if not POINTS[point] then error("SetPoint given " .. tostring(point), 3) end
	local other, to, x, y = ...
	if type(other) == "table" then
		if other == self then error("SetPoint to itself", 3) end
		if to ~= nil and not POINTS[to] then error("SetPoint to " .. tostring(to), 3) end
		if x ~= nil then Number("SetPoint", x) end
		if y ~= nil then Number("SetPoint", y) end
	else
		for i = 1, select("#", ...) do Number("SetPoint", (select(i, ...))) end
	end
end)
Strict("SetTexture", function(_, file) if type(file) == "string" then P.files[file] = true end end)
Strict("SetText", function(_, text)
	if text ~= nil and type(text) ~= "string" and type(text) ~= "number" then error("SetText given a " .. type(text), 3) end
end)
Strict("AddLine", function(_, text) if type(text) ~= "string" and type(text) ~= "number" then error("AddLine given a " .. type(text), 3) end end)

--------------------------------------------------------------------------------
-- the world
--------------------------------------------------------------------------------
local function Any(t) return t[math.random(#t)] end
local function Shown(f)
	while f do
		if not f.shown then return false end
		f = f.parent
	end
	return true
end
P.Shown = Shown
local function Named(t)
	local out = {}
	for k in pairs(t) do out[#out + 1] = k end
	table.sort(out, function(a, b) return tostring(a) < tostring(b) end)
	return out
end

function P.Ready(ns)
	P.ns = ns
	P.zones, P.dungeons = {}, Named(ns.Dungeons)
	for c, continent in ipairs(T.world) do
		for z, zone in ipairs(continent) do if ns.Zones[zone[1]] then P.zones[#P.zones + 1] = { c, z, zone[1] } end end
	end
end

local function Group(at, n)
	for i = 1, 5 do T.units["party" .. i], T.units["raid" .. i] = nil, nil end
	local kind = math.random() < 0.5 and "party" or "raid"
	for i = 1, n do
		T.units[kind .. i] = { name = "Ally" .. i, class = Any({ "MAGE", "WARRIOR", "DRUID" }), offline = math.random() < 0.2,
			file = math.random() < 0.8 and at.file or "Elwynn", floor = at.floor, x = math.random(), y = math.random(), c = at.c or 2, cx = math.random(), cy = math.random() }
	end
end
function P.ToZone(z)
	T.instance, T.inside, T.where = false, nil, { c = z[1], z = z[2] }
	local me = T.units.player
	me.file, me.floor, me.x, me.y, me.c, me.cx, me.cy = z[3], nil, math.random(), math.random(), z[1], math.random(), math.random()
	T.indoors = math.random() < 0.2
	Group(me, math.random(0, 4))
	T.Fire("PLAYER_ENTERING_WORLD")
	T.Fire("ZONE_CHANGED_NEW_AREA")
end
function P.ToDungeon(id)
	local d = P.ns.Dungeons[id]
	T.instance, T.inside = d.raid and "raid" or "party", d.name
	local floor = d.floors and Any(d.floors) or 0
	T.where = { file = d.floors and d.file or nil, floor = floor }
	local me = T.units.player
	me.file, me.floor, me.x, me.y, me.c = d.file, floor, math.random(), math.random(), nil
	Group(me, math.random(0, 4))
	T.Fire("PLAYER_ENTERING_WORLD")
	T.Fire("ZONE_CHANGED_NEW_AREA")
end
-- a battleground, an arena, or somewhere the client has no map of
function P.ToNowhere()
	T.instance, T.inside = Any({ "pvp", "arena", "party", false }), "Nowhere"
	T.where = { file = Any({ "WarsongGulch", "Nowhere" }) }
	T.units.player.file = nil
	T.Fire("PLAYER_ENTERING_WORLD")
	T.Fire("ZONE_CHANGED_NEW_AREA")
end
function P.Log(n)
	T.quests, T.watched, T.entry = {}, {}, 0
	for i = 1, n do
		if i % 5 == 1 then T.quests[#T.quests + 1] = { "Header " .. i, header = true, collapsed = math.random() < 0.2 } end
		local z, goals = Any(P.zones), {}
		for g = 1, math.random(0, 3) do goals[g] = { "Boars slain: " .. g .. "/8", math.random() < 0.5 } end
		T.quests[#T.quests + 1] = { "Quest " .. i, id = 100 + i, level = math.random(1, 83), goals = goals, complete = Any({ 1, -1, false }) or nil, pushable = true,
			tag = Any({ "Elite", "Group", false }) or nil, story = ("A tale. "):rep(math.random(0, 40)), asked = "Kill some.", money = math.random(0, 90000), xp = math.random(0, 20000),
			place = math.random() < 0.7 and { P.ns.Zones[z[3]][1], z[3], math.random(), math.random() } or nil, area = { math.random(), math.random(), 0.05, 0.05 },
			choices = math.random() < 0.3 and { { "Sword", "sword", 1, 2 }, { "Axe", "axe", 1, 3 } } or nil, given = math.random() < 0.3 and { { "Bread", "bread", 5, 1 } } or nil }
	end
	T.Fire("QUEST_LOG_UPDATE")
end

--------------------------------------------------------------------------------
-- the player's hands
--------------------------------------------------------------------------------
local WORDS = { "", "a", "elw", "Stormwind", "dire maul", "%", "%d+", "[", "(", "\195\177", "the ", "zzzz", "|cff", ("x"):rep(300), "ICC", " ", "dalaran" }
-- something with one of those scripts that's on the screen
local function Pick(...)
	local out = {}
	for _, f in ipairs(T.frames) do
		for i = 1, select("#", ...) do
			if f.scripts[(select(i, ...))] and Shown(f) then out[#out + 1] = f; break end
		end
	end
	return out[1] and Any(out)
end
local function Say(f) return (type(f.name) == "string" and f.name or f.kind) .. "#" .. f.serial .. (f.text_ and f.text_ ~= "" and " '" .. tostring(f.text_):sub(1, 20) .. "'" or "") end
local function Button() return Any({ "LeftButton", "LeftButton", "LeftButton", "RightButton", "MiddleButton" }) end

local plays = {
	{ 6, function() T.cursor = { math.random(0, T.screen[1]), math.random(0, T.screen[2]) } end, "cursor" },
	{ 10, function() local f = Pick("OnClick"); if f then P.Do("click " .. Say(f), f.Click, f, Button()) end end },
	{ 6, function()
		local f = Pick("OnEnter")
		if not f then return end
		P.Do("enter " .. Say(f), f.scripts.OnEnter, f)
		if f.scripts.OnLeave and math.random() < 0.8 then P.Do("leave " .. Say(f), f.scripts.OnLeave, f) end
	end },
	{ 5, function() local f = Pick("OnMouseWheel"); if f then for _ = 1, math.random(6) do P.Do("wheel " .. Say(f), f.scripts.OnMouseWheel, f, Any({ 1, 1, -1 })) end end end },
	{ 5, function()
		local f = Pick("OnMouseDown", "OnMouseUp")
		if not f then return end
		local b = Button()
		T.down = b == "LeftButton"
		if f.scripts.OnMouseDown then P.Do("down " .. Say(f), f.scripts.OnMouseDown, f, b) end
		if math.random() < 0.5 then T.cursor = { math.random(0, T.screen[1]), math.random(0, T.screen[2]) } P.Do("tick", T.Tick, 0.05) end
		T.down = false
		if f.scripts.OnMouseUp then P.Do("up " .. Say(f), f.scripts.OnMouseUp, f, b) end
	end },
	{ 2, function()
		local f = Pick("OnDragStart")
		if not f then return end
		P.Do("drag " .. Say(f), f.scripts.OnDragStart, f)
		P.Do("tick", T.Tick, 0.05)
		if f.scripts.OnDragStop then P.Do("drop " .. Say(f), f.scripts.OnDragStop, f) end
	end },
	{ 3, function()
		local f = Pick("OnValueChanged")
		if f then local lo, hi = f.lo or 0, f.hi or 1; P.Do("slide " .. Say(f), f.SetValue, f, lo + (hi - lo) * math.random()) end
	end },
	{ 3, function()
		local f = Pick("OnTextChanged")
		if not f then return end
		P.Do("focus " .. Say(f), f.SetFocus, f)
		P.Do("type " .. Say(f), f.SetText, f, Any(WORDS))
		local how = Any({ "OnEnterPressed", "OnEscapePressed", "none" })
		if f.scripts[how] then P.Do(how .. " " .. Say(f), f.scripts[how], f) end
	end },
	{ 5, function()
		local z = Any(P.zones)
		P.Do("look " .. z[3], function()
			local x, y = P.ns.Geometry.FromZone(z[3], math.random(), math.random())
			P.ns.Window[Any({ "CenterOn", "GlideTo" })](x, y, math.random() ^ 2 * 60)
		end)
	end },
	{ 2, function() local id = Any(P.dungeons); P.Do("dungeon " .. id, P.ns.DungeonMap.Open, id) end },
	{ 2, function() local z = Any(P.zones); P.Do("go " .. z[3], P.ToZone, z) end },
	{ 1, function() local id = Any(P.dungeons); P.Do("into " .. id, P.ToDungeon, id) end },
	{ 1, function() P.Do("nowhere", P.ToNowhere) end },
	{ 3, function()
		local key = Any(P.settings)
		local was = P.ns.Get(key)
		if type(was) == "boolean" then P.Do("set " .. key, P.ns.Set, key, not was) end
	end },
	{ 1, function() P.Do("style", P.ns.Set, "style", Any({ "forever", "dark" })) end },
	{ 1, function() P.Do("unexplored", P.ns.Set, "unexplored", Any({ "show", "dark", "hide" })) end },
	{ 2, function() P.Do("quests", P.Log, math.random(0, 25)) end },
	{ 1, function() P.Do("toggle", OpenMap_Toggle) end },
	{ 1, function()
		-- (the game's own binding can open a protected map in a fight; an addon can't, which is what's looked at)
		if T.combat and T.protected and GetBindingFromClick("M") ~= "OPENMAP_TOGGLE" then return end
		P.Do("key", T.Press, "M")
	end },
	{ 1, function() P.Do("blizzard", function() if WorldMapFrame.shown then WorldMapFrame:Hide() else WorldMapFrame:Show() end end) end },
	{ 1, function()
		T.combat = not T.combat
		P.Do("combat " .. tostring(T.combat), T.Fire, T.combat and "PLAYER_REGEN_DISABLED" or "PLAYER_REGEN_ENABLED")
	end },
	{ 2, function()
		local e = Any({ "QUEST_LOG_UPDATE", "QUEST_WATCH_UPDATE", "QUEST_POI_UPDATE", "QUEST_ITEM_UPDATE", "PARTY_MEMBERS_CHANGED", "RAID_ROSTER_UPDATE", "UPDATE_BINDINGS",
			"WORLD_MAP_UPDATE", "DISPLAY_SIZE_CHANGED", "UI_SCALE_CHANGED", "PLAYER_LEVEL_UP", "PLAYER_LOGOUT" })
		if e == "UPDATE_BINDINGS" and T.combat then return end      -- (the client has none then)
		if e == "DISPLAY_SIZE_CHANGED" then
			T.screen = Any({ { 1600, 900 }, { 1024, 768 }, { 800, 600 }, { 2560, 1080 } })
			UIParent.w, UIParent.h = T.screen[1], T.screen[2]
		end
		P.Do("event " .. e, T.Fire, e, e == "PLAYER_LEVEL_UP" and math.random(2, 80) or nil)
	end },
	{ 2, function() T.speed, T.facing, T.taxi, T.shift, T.level = Any({ 0, 7 }), math.random() * 6.28, math.random() < 0.1, math.random() < 0.3, math.random(1, 80) end },
	{ 1, function()
		local me = T.units.player
		T.corpse = math.random() < 0.5 and { file = me.file, x = math.random(), y = math.random(), c = me.c, cx = 0.5, cy = 0.5 } or nil
	end },
	{ 1, function()
		T.landmarks = {}
		local z = Any(P.zones)[3]
		for i = 1, math.random(5) do T.landmarks[i] = { z, "Tower " .. i, "Held", math.random(0, 200), math.random(), math.random() } end
	end },
	{ 1, function() P.Do("command", function() for _, fn in pairs(SlashCmdList) do fn(Any({ "", "reset", "config", "%%%" })) end end) end },
}
local sum = 0
for _, p in ipairs(plays) do sum = sum + p[1] end
function P.Play(n, seed)
	math.randomseed(seed)
	for _ = 1, n do
		local at, nth = math.random() * sum, 0
		repeat nth = nth + 1; at = at - plays[nth][1] until at <= 0 or nth == #plays
		T.focus = math.random() < 0.3 and Pick("OnEnter") or nil
		plays[nth][2]()
		P.Do("tick", T.Tick, Any({ 0.016, 0.016, 0.1, 1.1 }))
		-- (shut, there's little to do)
		if not P.ns.Window.IsOpen() and not WorldMapFrame.shown and math.random() < 0.5 then P.Do("open", P.ns.Window.Open) end
	end
end

--------------------------------------------------------------------------------
-- all of it, one after another
--------------------------------------------------------------------------------
-- every button and mark on the screen, pointed at and left; quests' and boxes' clicks are for the play above
function P.Point()
	local all = {}
	for _, f in ipairs(T.frames) do if f.scripts.OnEnter and Shown(f) then all[#all + 1] = f end end
	for _, f in ipairs(all) do
		P.Do("enter " .. Say(f), f.scripts.OnEnter, f)
		if f.scripts.OnLeave then P.Do("leave " .. Say(f), f.scripts.OnLeave, f) end
	end
	return #all
end
function P.Tour()
	local ns = P.ns
	P.Do("open", ns.Window.Open)
	for _, z in ipairs(P.zones) do
		P.Do("go " .. z[3], P.ToZone, z)
		local x0, y0, x1, y1 = ns.Geometry.Rect(z[3])
		for _, scale in ipairs({ 0, 6, 14, 40 }) do
			P.Do("look " .. z[3] .. " " .. scale, ns.Window.CenterOn, (x0 + x1) / 2, (y0 + y1) / 2, scale)
			for _ = 1, 3 do P.Do("tick", T.Tick, 0.6) end
			if scale == 14 then P.Point() end
		end
		P.Do("zone " .. z[3], ns.Window.ShowZone, z[3])
		P.Do("tick", T.Tick, 0.6)
	end
	for _, id in ipairs(P.dungeons) do
		local d = ns.Dungeons[id]
		P.Do("dungeon " .. id, ns.DungeonMap.Open, id)
		for i = 1, d.floors and #d.floors or 1 do
			P.Do("floor " .. id .. ":" .. i, ns.DungeonMap.Show, i)
			P.Do("tick", T.Tick, 0.1)
			P.Do("floor name", ns.DungeonMap.Floor)
		end
		P.Do("close " .. id, ns.DungeonMap.Close)
		P.Do("into " .. id, P.ToDungeon, id)
		P.Do("shut", ns.Window.Close)
		P.Do("open", ns.Window.Open)
		for _ = 1, 3 do P.Do("tick", T.Tick, 0.6) end
		P.Do("way " .. id, function() for _, at in ipairs(ns.Entrances) do if at[3] == id then ns.Window.CenterOn(at[4] or at[1], at[5] or at[2], 60) end end end)
		P.Do("close " .. id, ns.DungeonMap.Close)
		for _ = 1, 2 do P.Do("tick", T.Tick, 0.6) end
		P.Do("out " .. id, P.ToZone, P.zones[1])
	end
	-- each of the menu's tabs, all its boxes on and then off, and its sliders end to end
	P.Do("menu", ns.Panel.SetOpen, true)
	for _, tab in pairs(ns.Panel.tabs) do
		P.Do("tab " .. tostring(tab.key), tab.Click, tab)
		P.Point()
		for _ = 1, 2 do
			for _, f in ipairs({ unpack(T.frames) }) do
				if f.kind == "CheckButton" and Shown(f) and f.scripts.OnClick then P.Do("box " .. Say(f), f.Click, f); P.Do("tick", T.Tick, 0.02) end
			end
		end
		for _, f in ipairs({ unpack(T.frames) }) do
			if f.kind == "Slider" and f.scripts.OnValueChanged and f.lo and Shown(f) then
				for _, v in ipairs({ f.lo, f.hi, (f.lo + f.hi) / 2 }) do P.Do("slide " .. Say(f), f.SetValue, f, v); P.Do("tick", T.Tick, 0.02) end
			end
		end
	end
end
