-- The quest log beside the map, as the map upstream sits in has it: the zones and their quests, each with its goals under
-- it, and a click opens its page: what it asks, its story and its rewards (and, with Questie, the map goes to where its
-- goals are). It looks as Forever's does: zones on dark red bars, a box at each quest's end to track it, and a sheet of
-- parchment for the page. Read from the game's log, which it doesn't change but for folding a zone away, and
-- tracking, sharing or abandoning a quest when that's clicked.

local _, ns = ...
local L = ns.L

local Quests = {}
ns.Quests = Quests

local Window, Look = ns.Window, ns.Look
local PAD, TOP = 10, 34
local WIDTH = Window.QUESTS - 2 * PAD - 12
local WHITE = "Interface\\Buttons\\WHITE8X8"
-- the page's writing, that of what's done, and its titles'
local PAPER = { { 0.20, 0.11, 0.05 }, { 0.31, 0.19, 0.09 }, { 0, 0, 0 } }
local DARK = { { 0.90, 0.90, 0.90 }, { 0.55, 0.55, 0.55 }, { 1, 0.80, 0.10 } }      -- (... and in the dark style, with no paper)
local INK, FADED, HEAD = unpack(PAPER)
Look.Dress(function(dark) INK, FADED, HEAD = unpack(dark and DARK or PAPER) end)
-- one quest's marks on the map are Questie's, or without it Goals.lua's
local function Marks() return ns.Questie.IsHere() and ns.Questie or ns.Goals end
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
local ground = Sheet("BACKGROUND", WHITE, 0.11, 0.085, 0.065, 1)
ground:SetAllPoints(panel)
local well = CreateFrame("Frame", nil, panel)
well:SetPoint("TOPLEFT", panel, "TOPLEFT", 3, -TOP + 3)
well:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -1, 1)
Look.Backdrop(well, { bgFile = WHITE, edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 12,
	insets = { left = 3, right = 3, top = 3, bottom = 3 } }, { 0.035, 0.03, 0.027, 1 }, { 0.72, 0.5, 0.32, 1 }, { 0.05, 0.05, 0.055, 1 })
local grain = well:CreateTexture(nil, "BORDER")
grain:SetTexture("Interface\\AchievementFrame\\UI-Achievement-Parchment-Horizontal-Desaturated")
grain:SetVertexColor(0.3, 0.26, 0.23, 0.4)
grain:SetPoint("TOPLEFT", well, "TOPLEFT", 4, -4)
grain:SetPoint("BOTTOMRIGHT", well, "BOTTOMRIGHT", -4, 4)
Look.Dress(function(dark)
	Look.Show(grain, not dark)
	ground:SetVertexColor(unpack(dark and Look.FACE or { 0.11, 0.085, 0.065, 1 }))
end)
-- the page's: the torn parchment of the game's own quest windows (Forever's too), as it's drawn. The window is taller, so
-- its middle is laid an odd number of times, every other one upside down, for its stains to run on
local SHEET, TORN, MIDDLE = 318, 60, 214       -- its width, and the heights of its ends and its middle (px)
local FOOT = 27                                -- the buttons' room under it
local paper = {}
local function NoPaper() for _, pair in ipairs(paper) do for _, tex in ipairs(pair) do tex:Hide() end end end
local function Paper(high)
	local y, i = 0, 0
	local function Strip(h, from, to)
		i = i + 1
		local pair = paper[i] or {}
		paper[i] = pair
		for side, art in ipairs({ { "Left", 348 / 512, 1, 0, 174 }, { "RIGHT", 0, 136 / 256, 174, SHEET - 174 } }) do
			local tex = pair[side] or well:CreateTexture(nil, "ARTWORK")
			pair[side] = tex
			tex:SetTexture("Interface\\QuestFrame\\UI-QuestLogDualPane-" .. art[1])
			tex:SetTexCoord(art[2], art[3], from / 512, to / 512)
			tex:SetVertexColor(0.92, 0.90, 0.87)
			Look.Size(tex, art[5], h)
			tex:SetPoint("TOPLEFT", grain, "TOPLEFT", art[4], -y)
			tex:Show()
		end
		y = y + h
	end
	Strip(TORN, 76, 76 + TORN)
	local top, foot = 76 + TORN, 76 + TORN + MIDDLE
	local room = math.max(1, high - 2 * TORN)
	local times = 2 * math.floor(room / MIDDLE / 2) + 1
	for n = 1, times do
		if n % 2 == 1 then Strip(room / times, top, foot) else Strip(room / times, foot, top) end
	end
	Strip(TORN, foot, foot + TORN)
	for n = i + 1, #paper do for _, tex in ipairs(paper[n]) do tex:Hide() end end
end
local edge = Sheet("ARTWORK", WHITE, 0, 0, 0, 0.8)
edge:SetWidth(2)
edge:SetPoint("TOPLEFT", panel, "TOPLEFT", 0, 0)
edge:SetPoint("BOTTOMLEFT", panel, "BOTTOMLEFT", 0, 0)

local find = CreateFrame("EditBox", "OpenMapQuestSearch", panel, "InputBoxTemplate")
Quests.find = find
Look.Size(find, 166, 20)
find:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD + 6, -6)
find:SetAutoFocus(false)
Look.Field(find)
local hint = Look.Text(find, "GameFontDisable", L["Search quests..."])
hint:SetPoint("LEFT", find, "LEFT", 2, 0)
local tally = CreateFrame("Frame", nil, panel)
Look.Size(tally, 104, 20)
tally:SetPoint("LEFT", find, "RIGHT", 8, 0)
Look.Backdrop(tally, Look.BOX, { 0.03, 0.025, 0.02, 1 }, { 0.42, 0.31, 0.2, 1 })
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
	-- (setting a font is the dearest part of filling the log: only when it's another)
	local times = ns.Get("questText")
	if fs.font_ == font and fs.size_ == size and fs.times_ == times then return end
	fs.font_, fs.size_, fs.times_ = font, size, times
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

-- where a line's quest or zone is in the log now: it may have changed since the line was written. Nil if it's gone
local function At(line)
	local function Is(i)
		local title, _, _, _, isHeader, _, _, _, id = GetQuestLogTitle(i)
		if line.kind == "head" then return isHeader and title == line.text end
		return title and not isHeader and Key(title, id) == line.key
	end
	if Is(line.index) then return line.index end
	for i = 1, (GetNumQuestLogEntries()) do if Is(i) then return i end end
end

local function Track(index)
	if IsQuestWatched(index) then RemoveQuestWatch(index) else AddQuestWatch(index) end
	-- (the tracker draws itself again when the map's zone is chosen: running its code from here would taint it)
	ns.Position.Home()
end

-- does something with an entry of the game's log selected in it, as those of its functions that ask for no number need
local function With(index, fn)
	local was = GetQuestLogSelection()
	SelectQuestLogEntry(index)
	local a, b = fn()
	SelectQuestLogEntry(was)
	return a, b
end

local function CanShare(index)
	return With(index, GetQuestLogPushable) and (GetNumPartyMembers() > 0 or GetNumRaidMembers() > 1) and true or false
end
local function Share(index) With(index, function() QuestLogPushQuest() end) end

-- the game's own question comes first, as its log's button has it
local function Abandon(index)
	local name, items = With(index, function()
		SetAbandonQuest()
		return GetAbandonQuestName(), GetAbandonQuestItems()
	end)
	if not name then return end
	StaticPopup_Hide("ABANDON_QUEST")
	StaticPopup_Hide("ABANDON_QUEST_WITH_ITEMS")
	if items then StaticPopup_Show("ABANDON_QUEST_WITH_ITEMS", name, items) else StaticPopup_Show("ABANDON_QUEST", name) end
end

local function TrackText(watched) return watched and L["Untrack"] or TRACK_QUEST_ABBREV end

-- a right click's menu, over all: a click anywhere else shuts it
local away = CreateFrame("Button", nil, Window.frame)
away:SetFrameStrata("DIALOG")
away:SetAllPoints(UIParent)
away:RegisterForClicks("AnyUp")
away:Hide()
local menu = Look.Menu(away)
Quests.menu, Quests.away = menu, away
away:SetScript("OnClick", function() away:Hide() end)
away:SetScript("OnHide", function() menu:Hide() end)
menu:SetScript("OnHide", function() away:Hide() end)
panel:SetScript("OnHide", function() away:Hide() end)

local function Menu(line)
	local i = At(line)
	if not i then return end
	-- (it can stay open while the log changes)
	local function Do(fn)
		return function()
			local now = At(line)
			if now then fn(now) end
			Quests.Fill()
		end
	end
	menu:Fill({
		{ SHARE_QUEST_ABBREV, nil, CanShare(i) and Do(Share) or nil },
		{ TrackText(line.watched), nil, Do(Track) },
		{ ABANDON_QUEST_ABBREV, nil, Do(Abandon) },
	})
	local x, y = GetCursorPosition()
	local s = menu:GetEffectiveScale()
	menu:ClearAllPoints()
	menu:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", x / s, y / s)
	menu:SetClampedToScreen(true)
	Look.NoTip()
	away:Show()
	menu:Show()
end

local function Click(row, button)
	local line = row.line
	if button == "RightButton" then
		if line.kind ~= "head" then Menu(line) end
		return
	elseif line.kind == "head" then
		local i = At(line)
		if i and line.folded then ExpandQuestHeader(i) elseif i then CollapseQuestHeader(i) end
	elseif IsShiftKeyDown() then
		local i = At(line)
		if i then Track(i) end
	else
		open = line.key
		Marks().GoTo(line.id)
	end
	Quests.Fill()
end

local function TrackBox(parent)
	local box = CreateFrame("CheckButton", nil, parent)
	Look.Size(box, 16)
	Look.Backdrop(box, Look.BOX, { 0.09, 0.07, 0.055, 1 }, { 0.52, 0.38, 0.25, 1 })
	Look.Dress(function(dark) if dark then box:SetBackdropBorderColor(0.3, 0.3, 0.3, 1) end end)
	box:SetCheckedTexture(CHECK)
	box:SetHighlightTexture("Interface\\Buttons\\UI-CheckBox-Highlight", "ADD")
	return box
end

local function Row(i)
	local row = CreateFrame("Button", nil, list.body)
	row:SetWidth(WIDTH)
	Look.Hover(row)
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
	Look.Size(row.bar[3], 11, 2)
	row.down = Part("OVERLAY")
	Look.Size(row.down, 2, 11)
	Look.Dress(function(dark)
		row.bar[1]:SetVertexColor(unpack(dark and { 0, 0, 0 } or { 0.42, 0.26, 0.16 }))
		if dark then row.bar[2]:SetGradientAlpha("VERTICAL", 0.11, 0.11, 0.125, 1, 0.11, 0.11, 0.125, 1)
		else row.bar[2]:SetGradientAlpha("VERTICAL", 0.15, 0.055, 0.035, 1, 0.30, 0.12, 0.07, 1) end
		for _, sign in ipairs({ row.bar[3], row.down }) do sign:SetVertexColor(unpack(dark and Look.ACCENT or { 1, 0.82, 0 })) end
	end)
	row.text = Look.Text(row, "GameFontHighlight")
	row.tag = Look.Text(row, "GameFontHighlight")
	row.tag:SetJustifyH("RIGHT")
	row.box = TrackBox(row)
	row.box:SetPoint("TOPRIGHT", row, "TOPRIGHT", -2, -3)
	row.box:SetScript("OnClick", function()
		local i = At(row.line)
		if i then Track(i) end
		Quests.Fill()
	end)
	row.box:SetScript("OnEnter", function() Look.Tip(row.box, "ANCHOR_LEFT", TRACK_QUEST_ABBREV) end)
	row.box:SetScript("OnLeave", Look.NoTip)
	row:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	row:SetScript("OnClick", Click)
	row:SetScript("OnEnter", function()
		if row.line.kind == "head" then return end
		Marks().Point(row.line.id)
		Look.Tip(row, "ANCHOR_LEFT", row.line.title, L["Click: show what it asks for, and where."], L["Shift-click: track it or stop."],
			L["Right-click: share, track or abandon it."])
	end)
	row:SetScript("OnLeave", function()
		Marks().Point(nil)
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
			row.text:SetTextColor(unpack(Look.IsDark() and { 0.95, 0.95, 0.95 } or { 0.84, 0.77, 0.66 }))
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
-- its bar lies on the sheet's own margin, drawn in ink and only when there's more to read: the text is as wide without it
local WIDE = SHEET - 42
local page = Look.Scroll(well, WIDE, 100)
page:SetPoint("TOPLEFT", panel, "TOPLEFT", 21, -TOP - 12)
page.bar:SetPoint("TOPLEFT", page, "TOPRIGHT", 10, -Look.ARROW)
page.bar:SetWidth(6)
page.bar:GetThumbTexture():SetWidth(4)
Look.Dress(function(dark)
	if dark then return end
	page.bar:SetBackdropColor(0.25, 0.14, 0.06, 0.28)
	page.bar:SetBackdropBorderColor(0, 0, 0, 0)
	page.bar:GetThumbTexture():SetVertexColor(0.34, 0.19, 0.09)
end)
for _, arrow in ipairs(page.bar.arrows) do arrow:Hide() end
Quests.page = page
local texts, items = {}, {}
local under = page.body:CreateTexture(nil, "ARTWORK")      -- the rule under its title
under:SetTexture(WHITE)
Look.Dress(function(dark) under:SetVertexColor(unpack(dark and { 0.3, 0.3, 0.3, 1 } or { 0.3, 0.17, 0.07, 0.6 })) end)
Look.Size(under, WIDE, 1)
local xp = Look.Text(page.body, "NumberFontNormalSmall")        -- (white, as the game has it)
Quests.texts, Quests.items, Quests.xp = texts, items, xp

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
	Look.Size(b, 210, 40)
	local plate = b:CreateTexture(nil, "BACKGROUND")           -- (the game's, behind a reward's name)
	plate:SetTexture("Interface\\QuestFrame\\UI-QuestItemNameFrame")
	plate:SetTexCoord(11 / 128, 117 / 128, 11 / 64, 53 / 64)
	plate:SetPoint("TOPLEFT", b, "TOPLEFT", 38, 0)
	plate:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 0, 0)
	Look.Dress(function(dark) Look.Show(plate, not dark) end)
	b.icon = Look.Framed(b, 38)
	b.icon.slot:SetPoint("LEFT", b, "LEFT", 0, 0)
	b.many = Look.Text(b, "NumberFontNormalSmall")
	b.many:SetPoint("BOTTOMRIGHT", b.icon.slot, "BOTTOMRIGHT", -1, 2)
	b.name = Look.Text(b, "GameFontHighlightSmall")
	b.name:SetPoint("LEFT", b.icon.slot, "RIGHT", 8, 0)
	b.name:SetWidth(158)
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
	local function Write(size, text, ink, gap, x, font)
		if text == "" then return end
		t = t + 1
		local fs = texts[t] or Look.Text(page.body, "QuestFont")
		texts[t] = fs
		-- (the page's own letters, or in the dark style the interface's)
		local dark = Look.IsDark()
		Sized(fs, dark and "GameFontHighlight" or font or "QuestFont", dark and font and size - 2 or size)
		fs:SetShadowColor(0, 0, 0, dark and 1 or 0)            -- (ink on paper: a shadow makes it look twice printed)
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
			y = y + 5
			b:ClearAllPoints()
			b:SetPoint("TOPLEFT", page.body, "TOPLEFT", 0, -y)
			b:Show()
			y = y + 40
		end
	end
	Write(19, line.title, HEAD, 0, 0, "QuestTitleFont")
	Write(13, LEVEL .. " " .. line.level .. (line.zone and "  \226\128\162  " .. line.zone or ""), FADED, 4)
	under:SetPoint("TOPLEFT", page.body, "TOPLEFT", 0, -y - 5)
	Write(13, story.asked, INK, 14)
	for i, goal in ipairs(Goals(line.index)) do
		Write(13, "\226\128\162 " .. goal.text .. (goal.done and " (" .. COMPLETE .. ")" or ""), goal.done and FADED or INK, i == 1 and 9 or 4, 6)
	end
	Write(17, QUEST_DESCRIPTION, HEAD, 16, 0, "QuestTitleFont")
	Write(13, story.story, INK, 7)
	if #story.choices + #story.given > 0 or story.money > 0 or story.xp > 0 then
		Write(17, QUEST_REWARDS, HEAD, 16, 0, "QuestTitleFont")
		if #story.choices > 0 then Write(13, REWARD_CHOICES, INK, 7) end
		Row(story.choices)
		if #story.given > 0 or story.money > 0 or story.xp > 0 then
			Write(13, #story.choices > 0 and REWARD_ITEMS or REWARD_ITEMS_ONLY, INK, 8)
		end
		if story.money > 0 then Write(13, GetCoinTextureString(story.money), INK, 4) end
		if story.xp > 0 then
			Write(13, EXPERIENCE_COLON, INK, 4)
			xp:ClearAllPoints()
			xp:SetPoint("LEFT", texts[t], "LEFT", texts[t]:GetStringWidth() + 14, 0)
			Sized(xp, "NumberFontNormalSmall", 14)
			xp:SetText(tostring(story.xp))
		end
		Row(story.given)
	end
	Look.Show(xp, story.xp > 0)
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
-- under the sheet, as the game's own log has them
local deeds = CreateFrame("Frame", nil, well)
deeds:SetPoint("BOTTOMLEFT", well, "BOTTOMLEFT", 4, 4)
Look.Size(deeds, SHEET, FOOT)
local function Deed(i, text, fn)
	local b = Window.Button(deeds, text, function()
		local i = deeds.line and At(deeds.line)
		if i then fn(i) end
		Quests.Fill()
	end)
	Look.Size(b, SHEET / 3 - 2, 22)
	b:SetPoint("LEFT", deeds, "LEFT", (i - 1) * SHEET / 3 + 1, 0)
	return b
end
Quests.abandon = Deed(1, ABANDON_QUEST_ABBREV, Abandon)
Quests.share = Deed(2, SHARE_QUEST_ABBREV, Share)
Quests.track = Deed(3, TRACK_QUEST_ABBREV, Track)

local shown                                  -- the page last filled, so another starts at its top
function Quests.Fill()
	if not panel:IsShown() then return end
	stale = false
	local room = math.max(40, Window.frame:GetHeight() - Window.TOP - Window.BOTTOM - TOP - 11)
	list:SetHeight(room)
	page:SetHeight(room - 24 - FOOT)
	local all, quest, quests = Read()
	lines = Found(all, (find:GetText() or ""):lower())
	if not quest then open = nil end
	for _, part in ipairs({ list, find, tally }) do Look.Show(part, not quest) end
	for _, part in ipairs({ page, back, deeds }) do Look.Show(part, quest) end
	if quest then
		list.bar:Hide()
		deeds.line = quest
		Quests.track:SetText(TrackText(quest.watched))
		if CanShare(quest.index) then Quests.share:Enable() else Quests.share:Disable() end
		if Look.IsDark() then NoPaper() else Paper(room + 5 - FOOT) end
		FillPage(quest)
		if shown ~= quest.key then page.bar:SetValue(0) end
	else
		page.bar:Hide()
		NoPaper()
		count:SetText(L["Quests"] .. ": |cffffd100" .. quests .. "/" .. (MAX_QUESTLOG_QUESTS or 25) .. "|r")
		FillList()
	end
	shown = quest and quest.key
	Look.Show(empty, #lines == 0 and not quest)
end

-- a quest's page, by its id, beside the map even if the log wasn't there
function Quests.Open(id)
	open = id
	ns.Set("questLog", true)
	Quests.Fill()
end

-- the quest whose page is open, or nil
function Quests.Reading() return panel:IsShown() and open or nil end

-- faint with the map (Fade.lua): what's behind the writing lies in two or three layers
function Quests.Thin(at)
	local sheet = open and not Look.IsDark()
	local fill = Look.IsDark() and { 0.05, 0.05, 0.055 } or { 0.035, 0.03, 0.027 }
	ground:SetAlpha(ns.Fade.Share(at, sheet and 0.15 or 0.4) * (Look.IsDark() and Look.FACE[4] or 1))
	well:SetBackdropColor(fill[1], fill[2], fill[3], ns.Fade.Share(at, sheet and 0.15 or 0.6))
	grain:SetAlpha(at < 1 and 0 or 0.4)
	for _, pair in ipairs(paper) do for _, tex in ipairs(pair) do tex:SetAlpha(ns.Fade.Share(at, 0.7)) end end
end

-- (a resize's steps come in bursts: once a frame is enough; and so do the log's events, in a fight most of all: a few times
-- a second is)
local SOON = 0.2
local since, told = SOON, false
local function Stale() stale = true end
Window.OnTick(function(dt)
	since = since + dt
	if not stale and not (told and since >= SOON) then return end
	since, told = 0, false
	Quests.Fill()
end)
panel:SetScript("OnShow", Stale)
Window.OnChanged(Stale)
ns.OnSetting("questText", Stale)
ns.OnSetting("style", Stale)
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
events:RegisterEvent("PARTY_MEMBERS_CHANGED")      -- (with nobody to share with, it can't be)
events:RegisterEvent("RAID_ROSTER_UPDATE")
events:SetScript("OnEvent", function() told = true end)
Window.OnOpened(Quests.Fill)
