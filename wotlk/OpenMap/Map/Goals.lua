-- The player's own quests on the map, for those without Questie: where each is done, and where it's handed in when it's
-- complete. The places are what the client has for the game's own map (WorldMapFrame.lua's marks), which the server sends:
-- one for a quest on each zone's map. Drawn as the later client's: dots for one under way, "?" for a complete one.
-- The one pointed at, or whose page is open, has its area shaded (Areas.lua).

local _, ns = ...
local L = ns.L

local Goals = {}
ns.Goals = Goals

local Window, Look = ns.Window, ns.Look
local EVERY, ANEW = 1, 15                    -- seconds between looks when something's changed, and when nothing has
local FROM, FULL = 4.2, 5.2                  -- times the whole map's view they come in at: from when a zone fills it
local SIZE = 22                              -- px; the disc is some 18 of them
local TOGETHER = 12                          -- px: marks this near share a tooltip
-- by whether it's complete, then whether it's lit (Questie's: Media/NOTICE.md)
local MARKS = "Interface\\AddOns\\OpenMap\\Media\\Marks\\Quest"

local layer = CreateFrame("Frame", nil, Window.canvas)
layer:SetAllPoints(Window.canvas)
layer:SetFrameLevel(ns.Layers.top + 2)
local pins, list = {}, {}                    -- the pictures; and { id, index, title, done, x, y } for each place
Goals.pins, Goals.layer = pins, layer
local pointed                                -- the quest pointed at in the list beside the map
local stale, since = true, EVERY
local logged, log = false, ""                -- the log may have changed since; and what it had: selecting maps is felt, and it says so far more often than anything does
local lit, coming                            -- the quest marked out in the last drawing, and whether its area's still to come

local function Wanted() return ns.Get("questie") and not ns.Questie.IsLoaded() and not ns.Questie.IsHere() end

-- The client knows none of them while its own "Show Quest Objectives" is off (questPOI), and Questie turns that off for
-- good, for each character. It's on while the map needs it, and as it was after
local asking
local function Ask(on)
	if on and not asking and GetCVar("questPOI") == "0" then
		asking = true
		SetCVar("questPOI", "1")
	elseif not on and asking then
		asking = nil
		SetCVar("questPOI", "0")
	end
end

-- the quests' places on every map one of them has any on
local function Read()
	list = {}
	if stale then ns.Areas.Again() end
	Ask(Wanted())
	if not Wanted() then return true end
	local maps, quests = {}, {}
	for i = 1, (GetNumQuestLogEntries()) do
		local title, _, _, _, isHeader, _, isComplete, _, id = GetQuestLogTitle(i)
		if title and not isHeader and id then
			quests[id] = { id = id, index = i, title = title, done = isComplete == 1 or GetNumQuestLeaderBoards(i) == 0 }
			local map = GetQuestWorldMapAreaID(id)
			if map and map > 0 then maps[map] = true end
			quests[id].map = map
		end
	end
	if not next(maps) then return true end
	return ns.Position.OnMaps(maps, function(name, floor)
		local n = QuestMapUpdateAllQuests() or 0
		QuestPOIUpdateIcons()
		for i = 1, n do
			local id = QuestPOIGetQuestIDByVisibleIndex(i)
			local quest = id and quests[id]
			local _, mx, my = QuestPOIGetIconInfo(id or 0)
			local x, y
			if quest and mx and my and (mx ~= 0 or my ~= 0) then x, y = ns.Geometry.FromZone(name, mx, my, floor) end
			if x then list[#list + 1] = setmetatable({ x = x, y = y }, { __index = quest }) end
		end
	end)
end

-- which quests there are, and how far along
local function Log()
	local out = {}
	for i = 1, (GetNumQuestLogEntries()) do
		local _, _, _, _, isHeader, _, isComplete, _, id = GetQuestLogTitle(i)
		if not isHeader then
			out[#out + 1] = id or 0
			out[#out + 1] = isComplete or 0
			for j = 1, GetNumQuestLeaderBoards(i) do out[#out + 1] = select(3, GetQuestLogLeaderBoard(j, i)) and "d" or "-" end
		end
	end
	return table.concat(out, " ")
end

--------------------------------------------------------------------------------
-- the marks
--------------------------------------------------------------------------------
local function Lines(at)
	if at.done then return { { L["Complete: hand it in here"], 0.3, 0.8, 0.3 } } end
	local out, index = {}, ns.Areas.Index(at)
	for j = 1, index and GetNumQuestLeaderBoards(index) or 0 do
		local goal, _, done = GetQuestLogLeaderBoard(j, index)
		out[j] = done and { "- " .. (goal or ""), 0.5, 0.5, 0.5 } or "- " .. (goal or "")
	end
	return out
end

local function Enter(pin)
	Goals.Point(pin.at.id)
	local lines = Lines(pin.at)
	for _, other in ipairs(pins) do
		if other ~= pin and other:IsShown() and other.at.id ~= pin.at.id and (other.px - pin.px) ^ 2 + (other.py - pin.py) ^ 2 <= TOGETHER ^ 2 then
			lines[#lines + 1] = { other.at.title, 1, 0.82, 0 }
			for _, line in ipairs(Lines(other.at)) do lines[#lines + 1] = line end
		end
	end
	lines[#lines + 1] = { Look.Keys(L["Click: show the quest"]), 0.6, 0.6, 0.6 }
	Look.Tip(pin, "ANCHOR_RIGHT", pin.at.title, unpack(lines))
end

local function Pin(i)
	local pin = CreateFrame("Button", nil, layer)
	pin.disc = pin:CreateTexture(nil, "ARTWORK")
	pin.disc:SetAllPoints(pin)
	pin:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	pin:SetScript("OnEnter", Enter)
	pin:SetScript("OnLeave", function()
		Goals.Point(nil)
		Look.NoTip()
	end)
	pin:SetScript("OnClick", function(_, button)
		if Window.WasDragged() then return end
		if button == "RightButton" then return Window.Out() end
		ns.Quests.Open(pin.at.id)
	end)
	-- (the map can be dragged by them too)
	pin:SetScript("OnMouseDown", function(_, button) Window.Press(button) end)
	pin:SetScript("OnMouseUp", function() Window.Release() end)
	pins[i] = pin
	return pin
end

local function Draw()
	local n, view, areas = 0, Window.view, {}
	lit = pointed or ns.Quests.Reading()
	local alpha = math.max(0, math.min(1, (view:Times() - FROM) / (FULL - FROM)))
	if alpha > 0 then
		local level = layer:GetFrameLevel()      -- (it's raised with the window)
		for _, at in ipairs(list) do
			local x, y = view:ToScreen(at.x, at.y)
			local lit = lit == at.id
			if lit and not at.done then areas[#areas + 1] = at end
			local size = SIZE * ns.Get("iconSize") * ns.Questie.Grown(view:Times()) * (lit and 1.1 or 1)
			if x > -size and y > -size and x < view.w + size and y < view.h + size then
				n = n + 1
				local pin = pins[n] or Pin(n)
				pin.at, pin.px, pin.py = at, x, y
				Look.Size(pin, size)
				pin:SetPoint("CENTER", layer, "TOPLEFT", x, -y)
				pin:SetFrameLevel(level + (lit and 3 or at.done and 2 or 1))
				pin:SetAlpha(alpha)
				local file = MARKS .. (at.done and "Done" or "") .. (lit and "Lit" or "")
				if pin.file ~= file then
					pin.file = file
					pin.disc:SetTexture(file)
				end
				pin:Show()
			end
		end
	end
	for i = n + 1, #pins do pins[i]:Hide() end
	coming = ns.Areas.Draw(areas, view, alpha)
end
Window.OnDraw(Draw)

Window.OnTick(function(dt)
	since = since + dt
	if coming or lit ~= (pointed or ns.Quests.Reading()) then Draw() end
	if since < (stale and EVERY or ANEW) then
		if not logged or since < EVERY then return end
		logged = false
		if not Wanted() or Log() == log then return end
	end
	since, logged = 0, false
	stale = not Read()
	log = Wanted() and Log() or ""
	Draw()
end)

local function Again() stale, since = true, EVERY end
Window.OnOpened(Again)
Window.OnClosed(function() Ask(false) end)
ns.OnSetting("questie", Again)
ns.OnSetting("iconSize", Window.Redraw)
local events = CreateFrame("Frame")
events:RegisterEvent("QUEST_LOG_UPDATE")
events:RegisterEvent("QUEST_POI_UPDATE")
events:RegisterEvent("PLAYER_LOGOUT")           -- (before the client saves it)
events:SetScript("OnEvent", function(_, event)
	if event == "PLAYER_LOGOUT" then return Ask(false) end
	if event == "QUEST_LOG_UPDATE" then logged = true else stale = true end
end)

-- its marks larger and gold, or nil
function Goals.Point(quest)
	pointed = quest and quest > 0 and quest or nil
	if Window.IsOpen() then Draw() end
end

-- the map to a quest's place: the one nearest the player
function Goals.GoTo(quest)
	local px, py = ns.Units.PlayerPlace()
	local best, far
	for _, at in ipairs(list) do
		if at.id == quest then
			local d = px and (at.x - px) ^ 2 + (at.y - py) ^ 2 or 0
			if not far or d < far then best, far = at, d end
		end
	end
	if best then Window.GlideTo(best.x, best.y, math.max(Window.view.target, Window.view:Whole() * 6)) end
end
