-- The quest log beside the map, as the map upstream sits in has it: the zones and their quests, each with its goals under
-- it, and a click opens its page: what it asks, its story and its rewards (and, with Questie, the map goes to where its
-- goals are). It looks as Forever's does: zones on dark red bars, a box at each quest's end to track it, and a sheet of
-- parchment for the page. Read from the game's log, which it doesn't change but for folding a zone away and tracking a quest.

local _, ns = ...
local L = ns.L

local Quests = {}
ns.Quests = Quests

local Window, Look = ns.Window, ns.Look
local PAD, TOP = 10, 34
local WIDTH = Window.QUESTS - 2 * PAD - 12
local WHITE = "Interface\\Buttons\\WHITE8X8"
local INK, FADED = { 0.16, 0.09, 0.03 }, { 0.36, 0.27, 0.16 }        -- the page's writing, and that of what's done
local CHECK = "Interface\\Buttons\\UI-CheckBox-Check"

local panel = CreateFrame("Frame", nil, Window.frame)
Quests.panel = panel
panel:SetWidth(Window.QUESTS)
panel:SetPoint("TOPRIGHT", Window.frame, "TOPRIGHT", -Window.SIDE, -Window.TOP)
panel:SetPoint("BOTTOMRIGHT", Window.frame, "BOTTOMRIGHT", -Window.SIDE, Window.BOTTOM)
panel:EnableMouse(true)

local function Sheet(layer, file, r, g, b, a)
	local tex = panel:CreateTexture(nil, layer)
	tex:SetTexture(file)
	tex:SetVertexColor(r, g, b, a)
	return tex
end
-- a bar with the search over the list, and the list in a black well with a thin bronze edge
Sheet("BACKGROUND", WHITE, 0.11, 0.085, 0.065, 1):SetAllPoints(panel)
local well = CreateFrame("Frame", nil, panel)
well:SetPoint("TOPLEFT", panel, "TOPLEFT", 3, -TOP + 3)
well:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -1, 1)
well:SetBackdrop({ bgFile = WHITE, edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 12,
	insets = { left = 3, right = 3, top = 3, bottom = 3 } })
well:SetBackdropColor(0.035, 0.03, 0.027, 1)
well:SetBackdropBorderColor(0.72, 0.5, 0.32, 1)
local grain = well:CreateTexture(nil, "BORDER")
grain:SetTexture("Interface\\AchievementFrame\\UI-Achievement-Parchment-Horizontal-Desaturated")
grain:SetVertexColor(0.3, 0.26, 0.23, 0.4)
grain:SetPoint("TOPLEFT", well, "TOPLEFT", 4, -4)
grain:SetPoint("BOTTOMRIGHT", well, "BOTTOMRIGHT", -4, 4)
local paper = well:CreateTexture(nil, "ARTWORK")
paper:SetTexture("Interface\\AchievementFrame\\UI-Achievement-Parchment")
paper:SetTexCoord(0.05, 0.95, 0.03, 0.97)
paper:SetAllPoints(grain)
local edge = Sheet("ARTWORK", WHITE, 0, 0, 0, 0.8)
edge:SetWidth(2)
edge:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, 0)
edge:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 0, 0)

local find = CreateFrame("EditBox", "OpenMapQuestSearch", panel, "InputBoxTemplate")
Quests.find = find
Look.Size(find, 146, 20)
find:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD + 6, -6)
find:SetAutoFocus(false)
local hint = Look.Text(find, "GameFontDisable", L["Search quests..."])
hint:SetPoint("LEFT", find, "LEFT", 2, 0)
local tally = CreateFrame("Frame", nil, panel)
Look.Size(tally, 104, 20)
tally:SetPoint("LEFT", find, "RIGHT", 8, 0)
tally:SetBackdrop({ bgFile = WHITE, edgeFile = WHITE, edgeSize = 1 })
tally:SetBackdropColor(0.03, 0.025, 0.02, 1)
tally:SetBackdropBorderColor(0.42, 0.31, 0.2, 1)
local count = Look.Text(tally, "GameFontHighlightSmall")
count:SetPoint("CENTER", tally, "CENTER", 0, 0)
Quests.count = count
local empty = Look.Text(well, "GameFontDisable", L["No quests."])
empty:SetPoint("TOPLEFT", well, "TOPLEFT", PAD + 4, -14)
Quests.empty = empty

local list = Look.Scroll(well, WIDTH, 100)
list:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, -TOP - 5)
Quests.list = list

-- a text in a font of the game's, as much bigger as the settings say
local function Sized(fs, font, size)
	fs:SetFontObject(font)
	local file, own, flags = fs:GetFont()
	fs:SetFont(file, math.floor((size or own) * ns.Get("questText") + 0.5), flags)
end

local open                                   -- the quest whose page shows, by its id
local rows, lines = {}, {}
local stale = false                          -- something's changed since it was filled
Quests.rows = rows

local function Key(title, id) return id and id > 0 and id or title end

local function Goals(i)
	local out = {}
	for j = 1, GetNumQuestLeaderBoards(i) do
		local goal, _, done = GetQuestLogLeaderBoard(j, i)
		-- (what's to be had after how many, as "7/10 Boar Meat")
		local what, many = (goal or ""):match("^(.*):%s*(%d+%s*/%s*%d+)$")
		out[j] = { kind = "goal", text = what and many .. " " .. what or goal or "", done = done and true or false, index = i }
	end
	return out
end

-- what the log has now, a line each; the quest whose page is open; how many quests there are
local function Read()
	local out, page, zone = {}, nil, nil
	local entries, quests = GetNumQuestLogEntries()
	for i = 1, entries do
		local title, level, tag, _, isHeader, isCollapsed, isComplete, daily, id = GetQuestLogTitle(i)
		if isHeader then
			zone = title
			out[#out + 1] = { kind = "head", text = title, index = i, folded = isCollapsed }
		elseif title then
			local key = Key(title, id)
			local c = GetQuestDifficultyColor(level)
			local line = { kind = "quest", text = ("[%d] %s"):format(level, title), color = c, index = i, id = id, key = key, title = title,
				watched = IsQuestWatched(i), done = isComplete == 1, zone = zone, level = level }
			if isComplete == 1 then line.tag, line.tint = COMPLETE, { r = 0.3, g = 0.8, b = 0.3 }
			elseif isComplete == -1 then line.tag, line.tint = FAILED, { r = 1, g = 0.25, b = 0.25 }
			else line.tag = tag or (daily and DAILY) or nil end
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

-- the lines that have the searched words in them, with their zone's name; a quest's goals go with it
local function Found(all, words)
	if words == "" then return all end
	local out, head, quest, whole = {}, nil, nil, false
	local function Has(line) return line.text:lower():find(words, 1, true) end
	for i, line in ipairs(all) do
		if line.kind == "head" then
			head, whole = line, Has(line)
			if whole then out[#out + 1], head = line, nil end
		else
			if line.kind == "quest" then
				quest = whole or Has(line)
				for j = i + 1, #all do
					if all[j].kind ~= "goal" then break end
					quest = quest or Has(all[j])
				end
			end
			if quest then
				if head then out[#out + 1], head = head, nil end
				out[#out + 1] = line
			end
		end
	end
	return out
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
	-- a zone's: a dark red bar, with a yellow - or + at its end
	local function Part(layer, inset)
		local tex = row:CreateTexture(nil, layer)
		tex:SetTexture(WHITE)
		if inset then
			tex:SetPoint("TOPLEFT", row, "TOPLEFT", inset, -inset)
			tex:SetPoint("BOTTOMRIGHT", row, "BOTTOMRIGHT", -inset, inset)
		else
			tex:SetVertexColor(1, 0.82, 0)
			tex:SetPoint("CENTER", row, "RIGHT", -14, 0)
		end
		return tex
	end
	row.bar = { Part("BACKGROUND", 0), Part("BORDER", 1), Part("OVERLAY") }
	row.bar[1]:SetVertexColor(0.42, 0.26, 0.16)
	row.bar[2]:SetGradientAlpha("VERTICAL", 0.15, 0.055, 0.035, 1, 0.30, 0.12, 0.07, 1)
	Look.Size(row.bar[3], 11, 2)
	row.down = Part("OVERLAY")
	Look.Size(row.down, 2, 11)
	row.text = Look.Text(row, "GameFontHighlight")
	row.tag = Look.Text(row, "GameFontHighlight")
	row.tag:SetJustifyH("RIGHT")
	row.box = CreateFrame("CheckButton", nil, row)
	Look.Size(row.box, 16)
	row.box:SetPoint("TOPRIGHT", row, "TOPRIGHT", -2, -3)
	row.box:SetBackdrop({ bgFile = WHITE, edgeFile = WHITE, edgeSize = 1 })
	row.box:SetBackdropColor(0.09, 0.07, 0.055, 1)
	row.box:SetBackdropBorderColor(0.52, 0.38, 0.25, 1)
	row.box:SetCheckedTexture(CHECK)
	row.box:SetHighlightTexture("Interface\\Buttons\\UI-CheckBox-Highlight", "ADD")
	row.box:SetScript("OnClick", function()
		Track(row.line.index)
		Quests.Fill()
	end)
	row.box:SetScript("OnEnter", function() Look.Tip(row.box, "ANCHOR_LEFT", TRACK_QUEST_ABBREV) end)
	row.box:SetScript("OnLeave", Look.NoTip)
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

local BOX = 22                               -- the tracking box's room, at a quest's end
local function FillList()
	local y = 0
	for i, line in ipairs(lines) do
		local row = rows[i] or Row(i)
		local kind, h = line.kind, nil
		local quest = kind == "quest"
		row.line = line
		if i > 1 then y = y + (kind == "goal" and 2 or 9) end
		row:ClearAllPoints()
		row:SetPoint("TOPLEFT", list.body, "TOPLEFT", 0, -y)
		for _, part in ipairs(row.bar) do Look.Show(part, kind == "head") end
		Look.Show(row.down, kind == "head" and line.folded)
		Look.Show(row.box, quest)
		Look.Show(row.tag, quest and line.tag)
		row.text:ClearAllPoints()
		if kind == "head" then
			Sized(row.text, "GameFontHighlight", 15)
			row.text:SetPoint("TOPLEFT", row, "TOPLEFT", 9, -6)
			row.text:SetWidth(WIDTH - 36)
			row.text:SetText(line.text)
			row.text:SetTextColor(0.84, 0.77, 0.66)
			h = math.ceil(row.text:GetStringHeight()) + 12
		else
			local x, room = quest and 12 or 22, 4
			Sized(row.text, "GameFontHighlight", quest and 13 or 12)
			if quest then
				room = BOX + 4
				if line.tag then
					local c = line.tint or line.color
					Sized(row.tag, "GameFontHighlight", 12)
					row.tag:SetText("(" .. line.tag .. ")")
					row.tag:SetTextColor(c.r, c.g, c.b)
					row.tag:ClearAllPoints()
					row.tag:SetPoint("TOPRIGHT", row, "TOPRIGHT", -BOX - 4, -4)
					room = room + row.tag:GetStringWidth() + 6
				end
				row.box:SetChecked(line.watched and true or false)
			end
			row.text:SetPoint("TOPLEFT", row, "TOPLEFT", x, quest and -4 or 0)
			row.text:SetWidth(WIDTH - x - room)
			row.text:SetText((quest and "" or "- ") .. line.text)
			if quest then row.text:SetTextColor(line.color.r, line.color.g, line.color.b)
			elseif line.done then row.text:SetTextColor(0.5, 0.48, 0.44)
			else row.text:SetTextColor(0.8, 0.78, 0.74) end
			h = math.max(quest and 22 or 0, math.ceil(row.text:GetStringHeight()) + (quest and 6 or 1))
		end
		row:SetHeight(h)
		row:Show()
		y = y + h
	end
	for i = #lines + 1, #rows do rows[i]:Hide() end
	list:Fit(y + 8)
end

--------------------------------------------------------------------------------
-- a quest's page
--------------------------------------------------------------------------------
local page = Look.Scroll(well, WIDTH - 6, 100)
page:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD + 6, -TOP - 12)
Quests.page = page
local WIDE = WIDTH - 10
local texts, items = {}, {}
local under = page.body:CreateTexture(nil, "ARTWORK")      -- the rule under its title
under:SetTexture(WHITE)
under:SetVertexColor(0.3, 0.17, 0.07, 0.6)
Look.Size(under, WIDE, 1)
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
		Sized(fs, font)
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
			Sized(b.name, "GameFontHighlight", 12)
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
	Write("QuestFont", LEVEL .. " " .. line.level .. (line.zone and "  \226\128\162  " .. line.zone or ""), FADED, 2)
	under:SetPoint("TOPLEFT", page.body, "TOPLEFT", 0, -y - 5)
	Write("QuestFont", story.asked, INK, 13)
	for i, goal in ipairs(Goals(line.index)) do
		Write("QuestFontNormalSmall", "\226\128\162 " .. goal.text .. (goal.done and " (" .. COMPLETE .. ")" or ""), goal.done and FADED or INK, i == 1 and 8 or 2, 6)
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
back:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, -6)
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
	local room = math.max(40, Window.frame:GetHeight() - Window.TOP - Window.BOTTOM - TOP - 11)
	list:SetHeight(room)
	page:SetHeight(room - 14)
	local all, quest, quests = Read()
	lines = Found(all, (find:GetText() or ""):lower())
	if not quest then open = nil end
	for _, part in ipairs({ list, find, tally }) do Look.Show(part, not quest) end
	for _, part in ipairs({ page, paper, back, track }) do Look.Show(part, quest) end
	if quest then
		list.bar:Hide()
		track.index = quest.index
		track:SetChecked(quest.watched and true or false)
		FillPage(quest)
		if shown ~= quest.key then page.bar:SetValue(0) end
	else
		page.bar:Hide()
		count:SetText(L["Quests"] .. ": |cffffd100" .. quests .. "/" .. (MAX_QUESTLOG_QUESTS or 25) .. "|r")
		FillList()
	end
	shown = quest and quest.key
	Look.Show(empty, #lines == 0 and not quest)
end

-- (the log's events come in bursts, and so do a resize's steps: once a frame is enough)
local function Stale() stale = true end
Window.OnTick(function() if stale then Quests.Fill() end end)
panel:SetScript("OnShow", Stale)
Window.OnChanged(Stale)
ns.OnSetting("questText", Stale)
find:SetScript("OnTextChanged", function()
	Look.Show(hint, find:GetText() == "")
	list.bar:SetValue(0)
	Stale()
end)
find:SetScript("OnEscapePressed", function()
	find:SetText("")
	find:ClearFocus()
end)
find:SetScript("OnEnterPressed", function() find:ClearFocus() end)
local events = CreateFrame("Frame", nil, panel)
events:RegisterEvent("QUEST_LOG_UPDATE")
events:RegisterEvent("QUEST_ITEM_UPDATE")
events:RegisterEvent("QUEST_WATCH_UPDATE")
events:RegisterEvent("PLAYER_LEVEL_UP")
events:SetScript("OnEvent", Stale)
Window.OnOpened(Quests.Fill)

local log = CreateFrame("Button", nil, panel)
Quests.log = log
Look.Size(log, 20)
log.icon = Look.Framed(log, 18)
log.icon.slot:SetPoint("CENTER", log, "CENTER", 0, 0)
Look.SetIcon(log.icon, Look.Icon("INV_Misc_Book_08"))
log:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
log:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -PAD + 2, -6)
log:SetScript("OnEnter", function() Look.Tip(log, "ANCHOR_LEFT", QUEST_LOG, L["The game's own, to share a quest or drop it."]) end)
log:SetScript("OnLeave", Look.NoTip)
log:SetScript("OnClick", function()
	-- (its windows aren't an addon's to move in combat)
	if InCombatLockdown() then return ns.Say(L["the quest log can't be opened or closed in combat."]) end
	Window.Close()                           -- (it would open behind the map)
	ShowUIPanel(QuestLogFrame)
end)
