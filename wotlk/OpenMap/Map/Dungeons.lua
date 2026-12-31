-- The maps of dungeons and raids (upstream's Map/Dungeons.lua): the game's own pictures over the world's, a floor at a
-- time, with where the bosses are, and beside them the instance's levels, floors and bosses. A way in opens its map,
-- as does the search; inside one, the map key does, with the player and their group on it.

local _, ns = ...
local L = ns.L

local DungeonMap = {}
ns.DungeonMap = DungeonMap

local Window, Look = ns.Window, ns.Look
local OUTSIDE = 6                            -- times the whole map its way in is shown at
local WIDTH, HEIGHT = 1002, 668              -- of a map's picture, in 12 pieces of 256
local CARD, PAD = 214, 14                    -- px: the card at its left, and the room inside it
local CLOSEST = 4                            -- times the whole picture
local WHEEL = 1.25
local ROW = 18
local PIN = 24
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

local function Coloured(lo, hi)
	local level = UnitLevel("player") or 1
	local c = level < lo and GetQuestDifficultyColor(lo) or level > hi and GetQuestDifficultyColor(hi - 2) or { r = 1, g = 0.5, b = 0.25 }
	return ("|cff%02x%02x%02x%s|r"):format(c.r * 255, c.g * 255, c.b * 255, lo == hi and hi or lo .. "-" .. hi)
end

-- a line for each of its parts, with their levels
function DungeonMap.Parts(id)
	local d, lines = ns.Dungeons[id], {}
	for i, part in ipairs(d.parts) do
		local levels = Coloured(part[3], part[4])
		if #d.parts == 1 then
			lines[i] = (d.raid and L["Raid"] or L["Dungeon"]) .. "  " .. levels
		else
			local name = GetLFGDungeonInfo(part[1]) or part[2]
			lines[i] = (name:match("^.- %- (.+)$") or name) .. "  " .. levels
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
ground:SetPoint("TOPLEFT", sheet, "TOPLEFT", CARD, 0)
ground:SetPoint("BOTTOMRIGHT", sheet, "BOTTOMRIGHT", 0, 0)

local clip = CreateFrame("ScrollFrame", nil, sheet)
clip:SetPoint("TOPLEFT", sheet, "TOPLEFT", CARD, 0)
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

local card = CreateFrame("Frame", nil, sheet)
card:SetPoint("TOPLEFT", sheet, "TOPLEFT", 0, 0)
card:SetPoint("BOTTOMLEFT", sheet, "BOTTOMLEFT", 0, 0)
card:SetWidth(CARD)
card:SetFrameLevel(top + 5)
card:EnableMouse(true)
local paper = card:CreateTexture(nil, "BORDER")
paper:SetTexture("Interface\\AchievementFrame\\UI-Achievement-Parchment-Horizontal-Desaturated")
paper:SetVertexColor(0.42, 0.37, 0.32, 0.9)
paper:SetAllPoints(card)
local side = Look.Rule(card)
side:SetWidth(1)
side:SetPoint("TOPRIGHT", card, "TOPRIGHT", 0, 0)
side:SetPoint("BOTTOMRIGHT", card, "BOTTOMRIGHT", 0, 0)
local title = Look.Text(card, "GameFontNormalLarge")
title:SetPoint("TOPLEFT", card, "TOPLEFT", PAD, -14)
title:SetWidth(CARD - 2 * PAD)
DungeonMap.title = title
local parts = {}                             -- a line for each of its parts
local list = Look.Scroll(card, CARD - PAD - 18, 100)
list:SetPoint("TOPLEFT", card, "TOPLEFT", PAD, -60)
list.rows, list.heads = {}, {}
DungeonMap.list = list

--------------------------------------------------------------------------------
-- the card's lists
--------------------------------------------------------------------------------
local function Head(i, text, y)
	local h = list.heads[i]
	if not h then
		h = Look.Text(list.body, "GameFontNormal")
		h:SetTextColor(unpack(Look.HEAD))
		h.rule = Look.Rule(list.body)
		h.rule:SetPoint("LEFT", h, "RIGHT", 6, 0)
		list.heads[i] = h
	end
	h:ClearAllPoints()
	h:SetPoint("TOPLEFT", list.body, "TOPLEFT", 0, -y)
	h:SetText(text)
	h.rule:SetWidth(math.max(1, CARD - PAD - 32 - h:GetStringWidth()))
	h:Show()
	h.rule:Show()
end

local function Row(i)
	local row = CreateFrame("Button", nil, list.body)
	Look.Size(row, CARD - PAD - 22, ROW)
	row:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
	row.on = row:CreateTexture(nil, "BACKGROUND")
	row.on:SetTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight")
	row.on:SetBlendMode("ADD")
	row.on:SetVertexColor(1, 0.75, 0.3, 0.6)
	row.on:SetAllPoints(row)
	row.text = Look.Text(row, "GameFontHighlightSmall")
	row.text:SetPoint("LEFT", row, "LEFT", 4, 0)
	row.text:SetWidth(CARD - PAD - 30)
	row.text:SetHeight(ROW)
	row:SetScript("OnClick", function() if row.go then row.go() end end)
	row:SetScript("OnEnter", function() DungeonMap.Point(row.boss) end)
	row:SetScript("OnLeave", function() DungeonMap.Point(nil) end)
	list.rows[i] = row
	return row
end

local function FillCard()
	local d = ns.Dungeons[shown]
	title:SetText(DungeonMap.Name(shown))
	local lines = DungeonMap.Parts(shown)
	for i, line in ipairs(lines) do
		local fs = parts[i]
		if not fs then
			fs = Look.Text(card, "GameFontHighlightSmall")
			fs:SetPoint("TOPLEFT", title, "BOTTOMLEFT", 0, -6 - (i - 1) * 14)
			parts[i] = fs
		end
		fs:SetText(line)
		fs:Show()
	end
	for i = #lines + 1, #parts do parts[i]:Hide() end
	local y, n, heads = 2, 0, 0
	local function Line(text, on, boss, go)
		n = n + 1
		local row = list.rows[n] or Row(n)
		row:ClearAllPoints()
		row:SetPoint("TOPLEFT", list.body, "TOPLEFT", 0, -y)
		row.text:SetText(text)
		if go or not boss then row.text:SetTextColor(1, 1, 1) else row.text:SetTextColor(0.72, 0.68, 0.6) end
		row.boss, row.go = boss, go
		Look.Show(row.on, on)
		row:Show()
		y = y + ROW
	end
	local function Section(text)
		heads = heads + 1
		if heads > 1 then y = y + 10 end
		Head(heads, text, y)
		y = y + 20
	end
	if d.floors and #d.floors > 1 then
		Section(L["Floors"])
		for i in ipairs(d.floors) do Line(Floor(d, i), i == floor, nil, function() DungeonMap.Show(i) end) end
	end
	if #d.bosses > 0 then
		Section(L["Bosses"])
		for i, boss in ipairs(d.bosses) do
			Line(i .. ". " .. L[boss[1]], false, i, boss[2] and function() DungeonMap.Show(boss[2]) end)
		end
	end
	for i = n + 1, #list.rows do list.rows[i]:Hide() end
	for i = heads + 1, #list.heads do
		list.heads[i]:Hide()
		list.heads[i].rule:Hide()
	end
	local from = 14 + title:GetStringHeight() + 6 + #lines * 14 + 14
	list:ClearAllPoints()
	list:SetPoint("TOPLEFT", card, "TOPLEFT", PAD, -from)
	list:SetHeight(math.max(40, Window.view.h - from - 44))
	list:Fit(y)
end

local back = Window.Button(card, L["Back to the map"], function() DungeonMap.Close() end)
back:SetPoint("BOTTOMLEFT", card, "BOTTOMLEFT", PAD, 12)

--------------------------------------------------------------------------------
-- the picture and what's on it
--------------------------------------------------------------------------------
local pins, pointed = {}, nil
DungeonMap.pins = pins
local function Pin(i)
	local pin = CreateFrame("Button", nil, marks)
	pin.icon = pin:CreateTexture(nil, "ARTWORK")
	pin.icon:SetTexture("Interface\\LFGFrame\\UI-LFG-ICON-HEROIC")
	pin.icon:SetTexCoord(0, 0.625, 0, 0.625)
	pin.icon:SetAllPoints(pin)
	pin.number = Look.Text(pin, "GameFontNormalSmall")
	pin.number:SetFont(Look.FONT, 11, "OUTLINE")
	pin.number:SetPoint("CENTER", pin, "BOTTOMRIGHT", -2, 3)
	pin:RegisterForClicks("RightButtonUp")
	pin:SetScript("OnClick", function() DungeonMap.Close() end)
	pin:SetScript("OnEnter", function() Look.Tip(pin, "ANCHOR_RIGHT", pin.boss .. ". " .. L[ns.Dungeons[shown].bosses[pin.boss][1]]) end)
	pin:SetScript("OnLeave", Look.NoTip)
	pins[i] = pin
	return pin
end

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

local function PutPins()
	local n = 0
	if shown then
		for i, boss in ipairs(ns.Dungeons[shown].bosses) do
			if boss[2] == floor then
				n = n + 1
				local pin = pins[n] or Pin(n)
				pin.boss = i
				pin.number:SetText(tostring(i))
				Look.Size(pin, PIN * ns.Get("iconSize") * (pointed == i and 1.5 or 1))
				Put(pin, boss[3], boss[4])
			end
		end
	end
	for i = n + 1, #pins do pins[i]:Hide() end
end

-- a boss's mark, larger while it's pointed at in the list
function DungeonMap.Point(boss)
	pointed = boss
	if shown then PutPins() end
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
	PutPins()
	PutUnits()
end

local function Fit()
	local w, h = math.max(1, Window.view.w - CARD), Window.view.h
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
	local at, places = ns.Position.Inside(again)
	local d = ns.Dungeons[shown]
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
local function Cursor()
	local x, y = Window.Cursor()
	return x - CARD, y
end
local function Wheel(_, delta) view:ZoomAt(delta > 0 and WHEEL or 1 / WHEEL, Cursor()) end
clip:SetScript("OnMouseWheel", Wheel)
sheet:SetScript("OnMouseWheel", function() end)
clip:SetScript("OnMouseDown", function(_, button)
	moved = false
	if button == "LeftButton" then held = { Cursor() } end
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
	pointed = nil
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
	FillCard()
	view:CenterOn(WIDTH / 2, HEIGHT / 2, 0)
	Draw()
end

local since, sinceAnew
function DungeonMap.Open(id)
	if not Window.IsOpen() then Window.Open() end
	Look.NoTip()
	shown = id
	since, sinceAnew = EVERY, ANEW
	Window.canvas:Hide()
	ns.Info.over:Hide()
	Forget()
	Fit()
	sheet:Show()
	DungeonMap.Show(1, DungeonMap.Here() == id)
	if follow then Read(true) end
end

function DungeonMap.Close()
	if not shown then return end
	shown, floor, held = nil, nil, nil
	Look.NoTip()
	Forget()
	sheet:Hide()
	for _, tex in ipairs(pieces) do tex:SetTexture(nil) end      -- (their memory is the client's again)
	Window.canvas:Show()
	ns.Info.over:Show()
end

Window.OnGoing(DungeonMap.Close)
Window.OnClosed(DungeonMap.Close)
-- inside one the map opens on its own, or, as they've set it, on the world at its way in
local function Inside()
	local id = DungeonMap.Here()
	if not id then return end
	if ns.Get("dungeonMap") then return DungeonMap.Open(id) end
	DungeonMap.Close()
	for _, at in ipairs(ns.Entrances) do
		for _, there in ipairs(at[3]) do
			if there == id then return Window.CenterOn(at[1], at[2], Window.view:MinScale() * OUTSIDE) end
		end
	end
end
Window.OnOpened(Inside)
ns.OnSetting("dungeonMap", function() if Window.IsOpen() then Inside() end end)
Window.OnChanged(function()
	if not shown then return end
	Fit()
	FillCard()
	Draw()
end)
ns.OnSetting("iconSize", function() if shown then Draw() end end)
ns.OnSetting("arrowSize", function() if shown then Draw() end end)

Window.OnTick(function(dt)
	if not shown then return end
	if held and not IsMouseButtonDown("LeftButton") then held = nil end
	local x, y = Cursor()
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
	if arrow.x then ns.Units.Turn(arrow, GetPlayerFacing() or 0) end
	local names = {}
	for _, dot in pairs(dots) do
		local sx, sy = view:ToScreen(dot.x * WIDTH, dot.y * HEIGHT)
		if (sx - x) ^ 2 + (sy - y) ^ 2 <= REACH ^ 2 then names[#names + 1] = dot end
	end
	ns.Units.Say(names)
end)
