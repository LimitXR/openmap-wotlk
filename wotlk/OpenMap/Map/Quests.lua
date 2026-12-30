-- The quest log beside the map, as the map upstream sits in has it: the zones and their quests, each with its goals under
-- it, and a click opens its page: what it asks, its story and its rewards (and, with Questie, the map goes to where its
-- goals are). It's drawn with this client's own quest log's leather and paper. Read from the game's log, which it
-- doesn't change but for folding a zone away and tracking a quest.

local _, ns = ...
local L = ns.L

local Quests = {}
ns.Quests = Quests

local Window, Look = ns.Window, ns.Look
local PAD, LINE, GOAL, HEAD = 8, 19, 14, 24
local WIDTH = Window.QUESTS - 2 * PAD - 14
local INK, FADED = { 0.16, 0.09, 0.03 }, { 0.36, 0.27, 0.16 }        -- the page's writing, and that of what's done
local CHECK = "Interface\\Buttons\\UI-CheckBox-Check"

local panel = CreateFrame("Frame", nil, Window.frame)
Quests.panel = panel
panel:SetWidth(Window.QUESTS)
panel:SetPoint("TOPRIGHT", Window.frame, "TOPRIGHT", -Window.SIDE, -Window.TOP)
panel:SetPoint("BOTTOMRIGHT", Window.frame, "BOTTOMRIGHT", -Window.SIDE, Window.BOTTOM)
panel:EnableMouse(true)
-- the game's quest log's dark leather, and over it the list's edges
local leather = panel:CreateTexture(nil, "BACKGROUND")
leather:SetTexture("Interface\\QuestFrame\\UI-QuestLogDualPane-Left")
leather:SetTexCoord(0.32, 0.615, 0.15, 0.78)
leather:SetVertexColor(1.0, 0.92, 0.84)
leather:SetAllPoints(panel)
local paper = panel:CreateTexture(nil, "BORDER")
paper:SetTexture("Interface\\AchievementFrame\\UI-Achievement-Parchment")
paper:SetTexCoord(0.05, 0.95, 0.03, 0.97)
paper:SetPoint("TOPLEFT", panel, "TOPLEFT", 4, -31)
paper:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -2, 2)
local edge = panel:CreateTexture(nil, "ARTWORK")
edge:SetTexture("Interface\\Buttons\\WHITE8X8")
edge:SetVertexColor(0, 0, 0, 0.8)
edge:SetWidth(2)
edge:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, 0)
edge:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 0, 0)

local head = Look.Text(panel, "GameFontNormalLarge", QUEST_LOG)
head:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD + 2, -7)
local count = Look.Text(panel, "GameFontHighlightSmall")
count:SetPoint("LEFT", head, "RIGHT", 6, -1)
Quests.count = count
local rule = Look.Rule(panel)
rule:SetPoint("TOPLEFT", panel, "TOPLEFT", 2, -30)
rule:SetWidth(Window.QUESTS - 2)
local empty = Look.Text(panel, "GameFontDisable", L["No quests."])
empty:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD + 2, -42)
Quests.empty = empty

local list = Look.Scroll(panel, WIDTH, 100)
list:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, -37)
Quests.list = list

local open                                   -- the quest whose page shows, by its id
local rows, lines = {}, {}
local stale = false                          -- something's changed since it was filled
Quests.rows = rows

local function Key(title, id) return id and id > 0 and id or title end

local function Goals(i)
	local out = {}
	for j = 1, GetNumQuestLeaderBoards(i) do
		local goal, _, done = GetQuestLogLeaderBoard(j, i)
		out[j] = { kind = "goal", text = goal or "", done = done and true or false, index = i }
	end
	return out
end

-- what the log has now, a line each; the quest whose page is open; how many quests there are
local function Read()
	local out, page = {}, nil
	local entries, quests = GetNumQuestLogEntries()
	for i = 1, entries do
		local title, level, tag, _, isHeader, isCollapsed, isComplete, daily, id = GetQuestLogTitle(i)
		if isHeader then
			out[#out + 1] = { kind = "head", text = title, index = i, folded = isCollapsed }
		elseif title then
			local key = Key(title, id)
			local c = GetQuestDifficultyColor(level)
			local text = ("|cff%02x%02x%02x[%d%s] %s|r"):format(c.r * 255, c.g * 255, c.b * 255, level, tag and "+" or "", title)
			if isComplete == 1 then text = text .. " |cff40c040(" .. COMPLETE .. ")|r" end
			if isComplete == -1 then text = text .. " |cffff4040(" .. FAILED .. ")|r" end
			local line = { kind = "quest", text = text, index = i, id = id, key = key, title = title, watched = IsQuestWatched(i),
				done = isComplete == 1, daily = daily }
			out[#out + 1] = line
			if key == open then page = line end
			if isComplete ~= 1 then
				for _, goal in ipairs(Goals(i)) do
					goal.id, goal.key, goal.title = id, key, title
					out[#out + 1] = goal
				end
			end
		end
	end
	return out, page, quests or 0
end

local function Track(index)
	if IsQuestWatched(index) then RemoveQuestWatch(index) else AddQuestWatch(index) end
	-- (the tracker draws itself again when the map's zone is chosen: running its code from here would taint it)
	ns.Position.Home()
end

local function Click(row, button)
	local line = row.line
	if line.kind == "head" then
		if line.folded then ExpandQuestHeader(line.index) else CollapseQuestHeader(line.index) end
	elseif IsShiftKeyDown() then
		Track(line.index)
	elseif button == "LeftButton" then
		open = line.key
		ns.Questie.GoTo(line.id)
	end
	Quests.Fill()
end

local function Row(i)
	local row = CreateFrame("Button", nil, list.body)
	row:SetWidth(WIDTH)
	row:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
	row.bar = row:CreateTexture(nil, "BACKGROUND")
	row.bar:SetTexture("Interface\\AchievementFrame\\UI-Achievement-Category-Background")
	row.bar:SetTexCoord(0.012, 0.645, 0.06, 0.82)
	row.bar:SetAllPoints(row)
	row.icon = row:CreateTexture(nil, "ARTWORK")
	row.check = row:CreateTexture(nil, "ARTWORK")
	row.check:SetTexture(CHECK)
	Look.Size(row.check, 16)
	row.check:SetPoint("TOPRIGHT", row, "TOPRIGHT", 0, -1)
	row.text = Look.Text(row, "GameFontHighlightSmall")
	row:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	row:SetScript("OnClick", Click)
	row:SetScript("OnEnter", function()
		if row.line.kind == "head" then return end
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

-- where each kind's writing starts, and the least it's high
local LEFT, LEAST = { head = 24, quest = 20, goal = 34 }, { head = HEAD, quest = LINE, goal = GOAL }

local function FillList()
	local y = 0
	for i, line in ipairs(lines) do
		local row = rows[i] or Row(i)
		local kind, x = line.kind, LEFT[line.kind]
		row.line = line
		if kind == "head" and i > 1 then y = y + 6 elseif kind == "quest" then y = y + 3 end
		row:ClearAllPoints()
		row:SetPoint("TOPLEFT", list.body, "TOPLEFT", 0, -y)
		row.text:ClearAllPoints()
		row.text:SetPoint("TOPLEFT", row, "TOPLEFT", x, kind == "head" and -7 or kind == "quest" and -4 or -1)
		row.text:SetWidth(WIDTH - x - (kind == "quest" and 18 or 4))
		row.text:SetText(line.text)
		if kind == "head" then row.text:SetTextColor(1, 0.82, 0)
		elseif line.done then row.text:SetTextColor(0.55, 0.53, 0.48)
		else row.text:SetTextColor(0.86, 0.82, 0.74) end
		row.icon:ClearAllPoints()
		if kind == "head" then
			row.icon:SetTexture("Interface\\Buttons\\UI-" .. (line.folded and "Plus" or "Minus") .. "Button-Up")
			Look.Size(row.icon, 14)
			row.icon:SetPoint("TOPLEFT", row, "TOPLEFT", 7, -5)
		elseif kind == "quest" then
			row.icon:SetTexture("Interface\\GossipFrame\\" .. (line.done and (line.daily and "Daily" or "") .. "Active" or "Incomplete") .. "QuestIcon")
			Look.Size(row.icon, 16)
			row.icon:SetPoint("TOPLEFT", row, "TOPLEFT", 1, -2)
		else
			row.icon:SetTexture(line.done and CHECK or "Interface\\Buttons\\WHITE8X8")
			Look.Size(row.icon, line.done and 14 or 3)
			row.icon:SetPoint("CENTER", row, "TOPLEFT", 26, line.done and -7 or -6)
		end
		row.icon:SetVertexColor(1, line.kind == "goal" and not line.done and 0.82 or 1, line.kind == "goal" and not line.done and 0.4 or 1)
		Look.Show(row.bar, kind == "head")
		Look.Show(row.check, kind == "quest" and line.watched)
		local h = math.max(LEAST[kind], math.ceil(row.text:GetStringHeight()) + (kind == "quest" and 6 or 3))
		row:SetHeight(h)
		row:Show()
		y = y + h
	end
	for i = #lines + 1, #rows do rows[i]:Hide() end
	list:Fit(y + 6)
end

--------------------------------------------------------------------------------
-- a quest's page
--------------------------------------------------------------------------------
local page = Look.Scroll(panel, WIDTH - 6, 100)
page:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD + 6, -43)
Quests.page = page
local WIDE = WIDTH - 10
local texts, items = {}, {}
Quests.texts, Quests.items = texts, items

-- its writing and rewards: the client gives them for the entry that's selected in its own log, which is put back
local read
local function Story(line)
	if read and read.key == line.key and not read.missing then return read end
	local was = GetQuestLogSelection()
	SelectQuestLogEntry(line.index)
	local story, asked = GetQuestLogQuestText()
	read = { key = line.key, story = story or "", asked = asked or "", money = GetQuestLogRewardMoney() or 0,
		xp = GetQuestLogRewardXP and GetQuestLogRewardXP() or 0, choices = {}, given = {} }
	for kind, n in pairs({ choice = GetNumQuestLogChoices(), reward = GetNumQuestLogRewards() }) do
		for i = 1, n do
			local name, icon, many, quality = (kind == "choice" and GetQuestLogChoiceInfo or GetQuestLogRewardInfo)(i)
			if not name or name == "" then read.missing = true end        -- (not here yet: asked again when it is)
			table.insert(kind == "choice" and read.choices or read.given,
				{ name = name or "", icon = icon, many = many or 1, quality = quality, link = GetQuestLogItemLink(kind, i) })
		end
	end
	SelectQuestLogEntry(was)
	return read
end

local function Item(i)
	local b = CreateFrame("Button", nil, page.body)
	Look.Size(b, WIDE, 32)
	b.icon = Look.Framed(b, 28)
	b.icon.slot:SetPoint("LEFT", b, "LEFT", 2, 0)
	b.many = Look.Text(b, "NumberFontNormalSmall")
	b.many:SetPoint("BOTTOMRIGHT", b.icon.slot, "BOTTOMRIGHT", -1, 2)
	b.name = Look.Text(b, "GameFontHighlightSmall")
	b.name:SetPoint("LEFT", b.icon.slot, "RIGHT", 8, 0)
	b.name:SetWidth(WIDE - 42)
	b:SetScript("OnEnter", function()
		if not b.link then return end
		GameTooltip:SetOwner(b, "ANCHOR_LEFT")
		GameTooltip:SetHyperlink(b.link)
		GameTooltip:Show()
	end)
	b:SetScript("OnLeave", Look.NoTip)
	b:SetScript("OnClick", function() if b.link and IsModifiedClick() then HandleModifiedItemClick(b.link) end end)
	items[i] = b
	return b
end

local function FillPage(line)
	local story = Story(line)
	local y, t, n = 0, 0, 0
	local function Write(font, text, ink, gap, x)
		if text == "" then return end
		t = t + 1
		local fs = texts[t] or Look.Text(page.body, font)
		texts[t] = fs
		fs:SetFontObject(font)
		fs:SetShadowOffset(0, 0)
		fs:SetWidth(WIDE - (x or 0))
		fs:SetText(text)
		fs:SetTextColor(ink[1], ink[2], ink[3])
		y = y + gap
		fs:ClearAllPoints()
		fs:SetPoint("TOPLEFT", page.body, "TOPLEFT", x or 0, -y)
		fs:Show()
		y = y + math.ceil(fs:GetStringHeight())
	end
	local function Row(list_)
		for _, item in ipairs(list_) do
			n = n + 1
			local b = items[n] or Item(n)
			b.link = item.link
			Look.SetIcon(b.icon, { texture = item.icon or "Interface\\Icons\\INV_Misc_QuestionMark", square = true })
			b.many:SetText(item.many > 1 and tostring(item.many) or "")
			b.name:SetText(item.name)
			b.name:SetTextColor(INK[1], INK[2], INK[3])
			b.name:SetShadowOffset(0, 0)
			y = y + 4
			b:ClearAllPoints()
			b:SetPoint("TOPLEFT", page.body, "TOPLEFT", 0, -y)
			b:Show()
			y = y + 32
		end
	end
	Write("QuestTitleFont", line.title, INK, 0)
	Write("QuestFont", story.asked, INK, 6)
	for i, goal in ipairs(Goals(line.index)) do
		Write("QuestFontNormalSmall", "- " .. goal.text .. (goal.done and " (" .. COMPLETE .. ")" or ""), goal.done and FADED or INK, i == 1 and 8 or 2, 6)
	end
	Write("QuestTitleFont", QUEST_DESCRIPTION, INK, 14)
	Write("QuestFont", story.story, INK, 5)
	if #story.choices + #story.given > 0 or story.money > 0 or story.xp > 0 then
		Write("QuestTitleFont", QUEST_REWARDS, INK, 14)
		if #story.choices > 0 then Write("QuestFont", REWARD_CHOICES, INK, 4) end
		Row(story.choices)
		if #story.given > 0 or story.money > 0 or story.xp > 0 then
			Write("QuestFont", #story.choices > 0 and REWARD_ITEMS or REWARD_ITEMS_ONLY, INK, 6)
		end
		if story.money > 0 then Write("QuestFont", GetCoinTextureString(story.money), INK, 4, 6) end
		if story.xp > 0 then Write("QuestFont", EXPERIENCE_COLON .. " " .. story.xp, INK, 4, 6) end
		Row(story.given)
	end
	for i = t + 1, #texts do texts[i]:Hide() end
	for i = n + 1, #items do items[i]:Hide() end
	page:Fit(y + 10)
end

local back = Window.Button(panel, BACK, function()
	open = nil
	Quests.Fill()
end)
Quests.back = back
back:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, -5)
local track = Look.CheckBox(panel)
Quests.track = track
track:SetPoint("LEFT", back, "RIGHT", 6, 0)
track.text = Look.Text(track, "GameFontNormalSmall", TRACK_QUEST_ABBREV)
track.text:SetPoint("LEFT", track, "RIGHT", 1, 0)
track:SetScript("OnClick", function()
	if track.index then Track(track.index) end
	Quests.Fill()
end)

local shown                                  -- the page last filled, so another starts at its top
function Quests.Fill()
	if not panel:IsShown() then return end
	stale = false
	local room = math.max(40, Window.frame:GetHeight() - Window.TOP - Window.BOTTOM - 44)
	list:SetHeight(room)
	page:SetHeight(room - 12)
	local quest, quests
	lines, quest, quests = Read()
	if not quest then open = nil end
	for _, part in ipairs({ list, head, count }) do Look.Show(part, not quest) end
	for _, part in ipairs({ page, paper, back, track }) do Look.Show(part, quest) end
	if quest then
		list.bar:Hide()
		track.index = quest.index
		track:SetChecked(quest.watched and true or false)
		FillPage(quest)
		if shown ~= quest.key then page.bar:SetValue(0) end
	else
		page.bar:Hide()
		count:SetText(quests .. "/" .. (MAX_QUESTLOG_QUESTS or 25))
		FillList()
	end
	shown = quest and quest.key
	Look.Show(empty, #lines == 0)
end

-- (the log's events come in bursts, and so do a resize's steps: once a frame is enough)
local function Stale() stale = true end
Window.OnTick(function() if stale then Quests.Fill() end end)
panel:SetScript("OnShow", Stale)
Window.OnChanged(Stale)
local events = CreateFrame("Frame", nil, panel)
events:RegisterEvent("QUEST_LOG_UPDATE")
events:RegisterEvent("QUEST_ITEM_UPDATE")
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
