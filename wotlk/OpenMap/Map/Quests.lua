-- The quest log beside the map, as the map upstream sits in has it: the zones and their quests, each with its goals at
-- a click (and, with Questie, the map goes to where they are). Read from the game's own log, which it doesn't
-- change but for folding a zone away and tracking a quest.

local _, ns = ...
local L = ns.L

local Quests = {}
ns.Quests = Quests

local Window, Look = ns.Window, ns.Look
local PAD, LINE, GOAL = 8, 18, 14
local WIDTH = Window.QUESTS - 2 * PAD - 14

local panel = CreateFrame("Frame", nil, Window.frame)
Quests.panel = panel
panel:SetWidth(Window.QUESTS)
panel:SetPoint("TOPRIGHT", Window.frame, "TOPRIGHT", -Window.SIDE, -Window.TOP)
panel:SetPoint("BOTTOMRIGHT", Window.frame, "BOTTOMRIGHT", -Window.SIDE, Window.BOTTOM)
panel:EnableMouse(true)
local paper = panel:CreateTexture(nil, "BACKGROUND")
paper:SetTexture("Interface\\AchievementFrame\\UI-Achievement-Parchment-Horizontal-Desaturated")
paper:SetVertexColor(0.45, 0.38, 0.31)
paper:SetAllPoints(panel)
local edge = panel:CreateTexture(nil, "ARTWORK")
edge:SetTexture("Interface\\Buttons\\WHITE8X8")
edge:SetVertexColor(0, 0, 0, 0.8)
edge:SetWidth(2)
edge:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, 0)
edge:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 0, 0)

local head = Look.Text(panel, "GameFontNormalLarge", QUEST_LOG)
head:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD + 2, -7)
local rule = Look.Rule(panel)
rule:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, -29)
rule:SetWidth(Window.QUESTS - 2 * PAD)
local empty = Look.Text(panel, "GameFontDisable", L["No quests."])
empty:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD + 2, -40)
Quests.empty = empty

local list = Look.Scroll(panel, WIDTH, 100)
list:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, -36)
Quests.list = list

local open                                   -- the quest whose goals show, by its id
local rows, lines = {}, {}
local stale = false                          -- something's changed since it was filled
Quests.rows = rows

local function Key(title, id) return id and id > 0 and id or title end

-- what the log has now, a line each
local function Read()
	local out = {}
	for i = 1, (GetNumQuestLogEntries()) do
		local title, level, tag, _, isHeader, isCollapsed, isComplete, _, id = GetQuestLogTitle(i)
		if isHeader then
			out[#out + 1] = { kind = "head", text = title, index = i, folded = isCollapsed }
		elseif title then
			local key = Key(title, id)
			local c = GetQuestDifficultyColor(level)
			local text = ("|cff%02x%02x%02x[%d%s] %s|r"):format(c.r * 255, c.g * 255, c.b * 255, level, tag and "+" or "", title)
			if isComplete == 1 then text = text .. " |cff40c040(" .. COMPLETE .. ")|r" end
			out[#out + 1] = { kind = "quest", text = text, index = i, id = id, key = key, title = title, watched = IsQuestWatched(i) }
			if key == open then
				for j = 1, GetNumQuestLeaderBoards(i) do
					local goal, _, done = GetQuestLogLeaderBoard(j, i)
					out[#out + 1] = { kind = "goal", text = (done and "|cff999999- %s|r" or "- %s"):format(goal or ""), index = i, id = id, key = key }
				end
			end
		end
	end
	return out
end

local function Click(row, button)
	local line = row.line
	if line.kind == "head" then
		if line.folded then ExpandQuestHeader(line.index) else CollapseQuestHeader(line.index) end
	elseif IsShiftKeyDown() then
		if IsQuestWatched(line.index) then RemoveQuestWatch(line.index) else AddQuestWatch(line.index) end
		-- (the tracker draws itself again when the map's zone is chosen: running its code from here would taint it)
		ns.Position.Home()
	elseif button == "LeftButton" then
		open = open ~= line.key and line.key or nil
		if open then ns.Questie.GoTo(line.id) end
	end
	Quests.Fill()
end

local function Row(i)
	local row = CreateFrame("Button", nil, list.body)
	row:SetWidth(WIDTH)
	row:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
	row.icon = row:CreateTexture(nil, "ARTWORK")
	Look.Size(row.icon, 14)
	row.icon:SetPoint("TOPLEFT", row, "TOPLEFT", 0, -2)
	row.text = Look.Text(row, "GameFontHighlightSmall")
	row:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	row:SetScript("OnClick", Click)
	row:SetScript("OnEnter", function()
		if row.line.kind ~= "quest" then return end
		ns.Questie.Point(row.line.id)
		Look.Tip(row, "ANCHOR_LEFT", row.line.title, L["Click: show what it asks for, and where."], L["Shift-click: track it or stop."])
	end)
	row:SetScript("OnLeave", function()
		ns.Questie.Point(nil)
		Look.NoTip()
	end)
	rows[i] = row
	return row
end

function Quests.Fill()
	if not panel:IsShown() then return end
	stale = false
	list:SetHeight(math.max(40, Window.frame:GetHeight() - Window.TOP - Window.BOTTOM - 44))
	lines = Read()
	local y = 0
	for i, line in ipairs(lines) do
		local row = rows[i] or Row(i)
		row.line = line
		local x = line.kind == "head" and 18 or line.kind == "quest" and 18 or 26
		if line.kind == "head" and i > 1 then y = y + 5 end
		row:ClearAllPoints()
		row:SetPoint("TOPLEFT", list.body, "TOPLEFT", 0, -y)
		row.text:ClearAllPoints()
		row.text:SetPoint("TOPLEFT", row, "TOPLEFT", x, -3)
		row.text:SetWidth(WIDTH - x)
		row.text:SetText(line.text)
		if line.kind == "head" then row.text:SetTextColor(1, 0.82, 0) else row.text:SetTextColor(0.9, 0.87, 0.8) end
		if line.kind == "head" then
			row.icon:SetTexture("Interface\\Buttons\\UI-" .. (line.folded and "Plus" or "Minus") .. "Button-Up")
		elseif line.watched then
			row.icon:SetTexture("Interface\\Buttons\\UI-CheckBox-Check")
		end
		Look.Show(row.icon, line.kind == "head" or line.watched)
		local h = math.max(line.kind == "goal" and GOAL or LINE, math.ceil(row.text:GetStringHeight()) + 5)
		row:SetHeight(h)
		row:Show()
		y = y + h
	end
	for i = #lines + 1, #rows do rows[i]:Hide() end
	Look.Show(empty, #lines == 0)
	list:Fit(y)
end

-- (the log's events come in bursts, and so do a resize's steps: once a frame is enough)
local function Stale() stale = true end
Window.OnTick(function() if stale then Quests.Fill() end end)
panel:SetScript("OnShow", Stale)
Window.OnChanged(Stale)
local events = CreateFrame("Frame", nil, panel)
events:RegisterEvent("QUEST_LOG_UPDATE")
events:RegisterEvent("QUEST_WATCH_UPDATE")
events:RegisterEvent("PLAYER_LEVEL_UP")
events:SetScript("OnEvent", Stale)
Window.OnOpened(Quests.Fill)

local log = Window.Button(panel, L["Details"], function()
	-- (the game's own log, for the text, sharing and dropping a quest; its windows aren't an addon's to move in combat)
	if InCombatLockdown() then return ns.Say(L["the quest log can't be opened or closed in combat."]) end
	Window.Close()                           -- (it would open behind the map)
	ShowUIPanel(QuestLogFrame)
end)
Quests.log = log
log:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -PAD, -5)
