-- The maps of dungeons and raids (upstream's Map/Dungeons.lua): the game's own pictures over the world's, a floor at a
-- time. A way in opens its map, as does the search; inside one, the map key does, with the player and their group on it.

local _, ns = ...
local L = ns.L

local DungeonMap = {}
ns.DungeonMap = DungeonMap

local Window, Look = ns.Window, ns.Look
local OUTSIDE = 6                            -- times the whole map its way in is shown at
local WIDTH, HEIGHT = 1002, 668              -- of a map's picture, in 12 pieces of 256
local CLOSEST = 4                            -- times the whole picture
local WHEEL = 1.25
local EVERY = 0.1                            -- seconds between looks for the group on the floor shown
local ANEW = 1                               -- ... and for the floor the player is on
local REACH = 10                             -- px from a dot its name shows

--------------------------------------------------------------------------------
-- what's known of them
--------------------------------------------------------------------------------
-- its name as the client has it, where that's a dungeon of one part: a part's name otherwise is only a wing's
function DungeonMap.Name(id)
	local d = ns.Dungeons[id]
	if GetLocale():sub(1, 2) == "en" or #d.parts > 1 then return L[d.name] end
	return GetLFGDungeonInfo(d.parts[1][1]) or L[d.name]
end

-- the world its way in is in, or nil
function DungeonMap.World(id)
	for _, at in ipairs(ns.Entrances) do
		if at[3] == id then return ns.Geometry.WorldAt(at[1]) end
	end
end

local function Coloured(lo, hi)
	local level = UnitLevel("player") or 1
	local c = level < lo and GetQuestDifficultyColor(lo) or level > hi and GetQuestDifficultyColor(hi - 2) or { r = 1, g = 0.5, b = 0.25 }
	return ("|cff%02x%02x%02x%s|r"):format(c.r * 255, c.g * 255, c.b * 255, lo == hi and hi or lo .. "-" .. hi)
end

local function Part(part) return GetLFGDungeonInfo(part[1]) or part[2] end
-- a way in's: with a wing of its own, that one's
function DungeonMap.WayName(id, wing) return wing and Part(ns.Dungeons[id].parts[wing]) or DungeonMap.Name(id) end

-- a line for each of its parts, or only for that one, with their levels
function DungeonMap.Parts(id, only)
	local d, lines = ns.Dungeons[id], {}
	for i, part in ipairs(d.parts) do
		local levels = Coloured(part[3], part[4])
		if #d.parts == 1 then
			lines[1] = (d.raid and L["Raid"] or L["Dungeon"]) .. "  " .. levels
		elseif not only or only == i then
			local name = Part(part)
			lines[#lines + 1] = (name:match("^.- %- (.+)$") or name) .. "  " .. levels
		end
	end
	return lines
end

-- a floor's name: the client's, upstream's, or its number
local function Floor(d, i)
	local name = _G["DUNGEON_FLOOR_" .. d.file:upper() .. d.floors[i]] or d.names and d.names[i] and L[d.names[i]]
	return name and name:gsub("%s+$", "") or L["Floor %d"]:format(i)
end

--------------------------------------------------------------------------------
-- its frames
--------------------------------------------------------------------------------
local shown, floor                           -- the instance on show, and which of its floors
local follow                                 -- the floor shown is the player's
local top = ns.Layers.top

local sheet = CreateFrame("Frame", nil, Window.area)
sheet:SetAllPoints(Window.area)
sheet:SetFrameLevel(top + 1)
sheet:EnableMouse(true)
sheet:EnableMouseWheel(true)
sheet:Hide()
DungeonMap.sheet = sheet
local dark = sheet:CreateTexture(nil, "BACKGROUND")
dark:SetTexture("Interface\\Buttons\\WHITE8X8")
dark:SetVertexColor(0.05, 0.04, 0.03)
dark:SetAllPoints(sheet)
local ground = sheet:CreateTexture(nil, "BORDER")
ground:SetTexture("Interface\\AchievementFrame\\UI-Achievement-Parchment-Horizontal-Desaturated")
ground:SetVertexColor(0.30, 0.25, 0.20, 0.9)
ground:SetAllPoints(sheet)
Look.Dress(function(style) Look.Show(ground, not style) end)

local clip = CreateFrame("ScrollFrame", nil, sheet)
clip:SetPoint("TOPLEFT", sheet, "TOPLEFT", 0, 0)
clip:SetFrameLevel(top + 1)
clip:EnableMouse(true)
clip:EnableMouseWheel(true)
local board = CreateFrame("Frame", nil, clip)
clip:SetScrollChild(board)
board:SetFrameLevel(top + 2)
local pieces = {}
for i = 1, 12 do pieces[i] = board:CreateTexture(nil, "ARTWORK") end
DungeonMap.pieces = pieces
local none = Look.Text(sheet, "GameFontNormal", L["The game has no map of this one."])
none:SetPoint("CENTER", clip, "CENTER", 0, 0)
local marks = CreateFrame("Frame", nil, board)
marks:SetAllPoints(board)
marks:SetFrameLevel(top + 4)
local view = ns.View.New(WIDTH, HEIGHT, { 0, 0, WIDTH, HEIGHT })
view.max, view.times = 1e9, CLOSEST
DungeonMap.view = view

--------------------------------------------------------------------------------
-- the picture and what's on it
--------------------------------------------------------------------------------
local arrow = marks:CreateTexture(nil, "OVERLAY")
arrow:SetTexture("Interface\\Minimap\\MinimapArrow")
arrow:Hide()
DungeonMap.arrow = arrow
local dots, spare = {}, {}
DungeonMap.dots = dots

local function Put(region, x, y)
	local sx, sy = view:ToScreen(x * WIDTH, y * HEIGHT)
	region:ClearAllPoints()
	region:SetPoint("CENTER", board, "TOPLEFT", sx, -sy)
	region:Show()
end

local function PutUnits()
	if arrow.x then
		Look.Size(arrow, ns.Units.ArrowSize())
		Put(arrow, arrow.x, arrow.y)
	else
		arrow:Hide()
	end
	for _, dot in pairs(dots) do Put(dot, dot.x, dot.y) end
end

local function Draw()
	local s = view.scale
	local x, y = view:ToScreen(0, 0)
	for i, tex in ipairs(pieces) do
		tex:ClearAllPoints()
		tex:SetPoint("TOPLEFT", board, "TOPLEFT", x + (i - 1) % 4 * 256 * s, -y - math.floor((i - 1) / 4) * 256 * s)
		Look.Size(tex, 256 * s)
	end
	PutUnits()
end

local function Fit()
	local w, h = math.max(1, Window.view.w), Window.view.h
	for _, f in ipairs({ clip, board }) do Look.Size(f, w, h) end
	view:Resize(w, h)
end

local function Drop(unit)
	dots[unit]:Hide()
	spare[#spare + 1] = dots[unit]
	dots[unit] = nil
end

local function Forget()
	arrow.x = nil
	arrow:Hide()
	for unit in pairs(dots) do Drop(unit) end
	ns.Units.Say({})
end

-- the player and their group, where the floor on show is theirs
local function Read(again)
	local d = ns.Dungeons[shown]
	local at, places = ns.Position.Inside(again, #(d.floors or {}) > 1)
	local theirs
	for i, n in ipairs(d.floors or {}) do if n == at then theirs = i end end
	-- (a first floor whose picture is there twice is in the data once)
	if at == 0 and not theirs then theirs = 1 end
	if theirs and follow and theirs ~= floor then DungeonMap.Show(theirs, true) end
	if theirs ~= floor then places = {} end
	local me = places and places.player
	arrow.x, arrow.y = nil, nil
	if me and ns.Get("playerArrow") then arrow.x, arrow.y = me[1], me[2] end
	for unit in pairs(dots) do if not places or not places[unit] or not ns.Get("group") then Drop(unit) end end
	for unit, p in pairs(ns.Get("group") and places or {}) do
		if unit ~= "player" then
			local dot = dots[unit] or table.remove(spare) or ns.Units.NewDot(marks)
			dots[unit] = dot
			dot.x, dot.y = p[1], p[2]
			ns.Units.Colour(dot, unit)
		end
	end
	PutUnits()
end

--------------------------------------------------------------------------------
-- the mouse: the wheel zooms, dragging moves, the right button goes back
--------------------------------------------------------------------------------
local held, moved
local function Wheel(_, delta) view:ZoomAt(delta > 0 and WHEEL or 1 / WHEEL, Window.Cursor()) end
clip:SetScript("OnMouseWheel", Wheel)
sheet:SetScript("OnMouseWheel", function() end)
clip:SetScript("OnMouseDown", function(_, button)
	moved = false
	Window.CloseDrop()
	if button == "LeftButton" then held = { Window.Cursor() } end
end)
clip:SetScript("OnMouseUp", function(_, button)
	held = nil
	if button == "RightButton" then DungeonMap.Close() end
end)
sheet:SetScript("OnMouseUp", function(_, button) if button == "RightButton" then DungeonMap.Close() end end)

--------------------------------------------------------------------------------
-- opening and closing it
--------------------------------------------------------------------------------
function DungeonMap.Shown() return shown, floor end
-- the floor on show, for one of more than one, and all their names
function DungeonMap.Floor()
	local d = shown and ns.Dungeons[shown]
	if not d or not d.floors or #d.floors < 2 then return end
	local names = {}
	for i in ipairs(d.floors) do names[i] = Floor(d, i) end
	return names[floor], floor, names
end
-- the instance the player is in, if there's a map of it
function DungeonMap.Here()
	local id = ns.Position.Dungeon()
	return id and ns.Dungeons[id].floors and id or nil
end

-- one of its floors; theirs: the player's own, kept to while they move about
function DungeonMap.Show(i, theirs)
	local d = ns.Dungeons[shown]
	floor = i
	follow = theirs or false
	Look.Show(none, not d.floors)
	for k, tex in ipairs(pieces) do
		if d.floors then
			local n = d.floors[i]
			if d.own then
				tex:SetTexture(("Interface\\AddOns\\OpenMap\\Media\\Dungeons\\%s%d_%d"):format(d.file, n, k))
			else
				tex:SetTexture(("Interface\\WorldMap\\%s\\%s%s%d"):format(d.file, d.file, n > 0 and n .. "_" or "", k))
			end
		end
		Look.Show(tex, d.floors)
	end
	view:CenterOn(WIDTH / 2, HEIGHT / 2, 0)
	Draw()
end

local since, sinceAnew
-- i: the floor it opens on, if the player isn't in it
function DungeonMap.Open(id, i)
	if not Window.IsOpen() then Window.Open() end
	Window.CloseDrop()                       -- (another's floors)
	ns.Cosmic.Close()
	Look.NoTip()
	shown = id
	since, sinceAnew = EVERY, ANEW
	Window.canvas:Hide()
	ns.Info.over:Hide()
	Forget()
	Fit()
	sheet:Show()
	DungeonMap.Show(i or 1, DungeonMap.Here() == id)
	if follow then Read(true) end
end

function DungeonMap.Close()
	if not shown then return end
	shown, floor, held = nil, nil, nil
	Window.CloseDrop()                       -- (its floors can't be picked any more)
	Look.NoTip()
	Forget()
	sheet:Hide()
	for _, tex in ipairs(pieces) do tex:SetTexture(nil) end      -- (their memory is the client's again)
	Window.canvas:Show()
	ns.Info.over:Show()
end

-- faint, it's the picture itself that's seen (Fade.lua)
function DungeonMap.Thin(at)
	dark:SetAlpha(ns.Fade.Share(at, 0.1))
	ground:SetAlpha(at < 1 and 0 or 0.9)
	for _, tex in ipairs(pieces) do tex:SetAlpha(ns.Fade.Share(at, 0.9)) end
end

Window.OnGoing(DungeonMap.Close)
Window.OnClosed(DungeonMap.Close)
-- inside one the map opens on its own, or, as they've set it for those the client has none of, on the world at its way in
local function Inside()
	local id = DungeonMap.Here()
	if not id then return end
	if ns.Get("dungeonMap") or not ns.Dungeons[id].own then return DungeonMap.Open(id) end
	DungeonMap.Close()
	for _, at in ipairs(ns.Entrances) do
		if at[3] == id then return Window.CenterOn(at[1], at[2], Window.view:Whole() * OUTSIDE) end
	end
end
Window.OnOpened(Inside)
ns.OnSetting("dungeonMap", function() if Window.IsOpen() then Inside() end end)
Window.OnChanged(function()
	if not shown then return end
	Fit()
	Draw()
end)
for _, key in ipairs({ "iconSize", "arrowSize" }) do ns.OnSetting(key, function() if shown then Draw() end end) end

Window.OnTick(function(dt)
	if not shown then return end
	if held and not IsMouseButtonDown("LeftButton") then held = nil end
	local x, y = Window.Cursor()
	if held then
		moved = moved or math.max(math.abs(x - held[1]), math.abs(y - held[2])) > 4
		if moved and (x ~= held[1] or y ~= held[2]) then
			view:Pan(x - held[1], y - held[2])
			held = { x, y }
			Draw()
		end
	end
	if view:Step(dt) then Draw() end
	if DungeonMap.Here() ~= shown then return end
	since, sinceAnew = since + dt, sinceAnew + dt
	if since >= EVERY then
		since = 0
		Read(sinceAnew >= ANEW)
		if sinceAnew >= ANEW then sinceAnew = 0 end
		if not shown then return end
	end
	-- (the player in every frame: a dungeon's map is so close that they'd be seen to jump)
	if arrow.x then
		local nx, ny = ns.Position.Step()
		if nx and (nx ~= arrow.x or ny ~= arrow.y) then
			arrow.x, arrow.y = nx, ny
			Put(arrow, nx, ny)
		end
	end
	local facing = GetPlayerFacing() or 0
	if arrow.x and facing ~= arrow.facing then
		arrow.facing = facing
		ns.Units.Turn(arrow, facing)
	end
	if not next(dots) then return end
	local names = {}
	for _, dot in pairs(dots) do
		local sx, sy = view:ToScreen(dot.x * WIDTH, dot.y * HEIGHT)
		if (sx - x) ^ 2 + (sy - y) ^ 2 <= REACH ^ 2 then names[#names + 1] = dot end
	end
	ns.Units.Say(names)
end)
