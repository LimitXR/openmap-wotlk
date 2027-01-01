-- The settings (upstream's Map/Panel.lua): a window of its own, always the same size, with its sections down the left and
-- what the map shows, its look and its sizes in them. The OpenMap button on the map's edge opens it, and so do the one by
-- the minimap and the game's Interface options (Access.lua). Over that button on the map are three more, which the arrow
-- between them folds away.

local _, ns = ...
local L = ns.L

local Panel = {}
ns.Panel = Panel

local Window, Look = ns.Window, ns.Look
local Icon, Show = Look.Icon, Look.Show
local WIDTH, HEIGHT, PAD, GAP = 800, 560, 16, 16
local NAV, TOP, HEAD = 180, 34, 32           -- the sections' width, px over what's in the window, and a page's name
local PAGE = WIDTH - 3 * PAD - NAV - 14      -- a page's width, by its scroll bar
local COL = (PAGE - GAP) / 2
local ROW, HEADING = 22, 32
local BUTTON, BETWEEN, ARROW, LOW = 36, 4, 16, 48      -- the map's edge's buttons, px between them, the arrow's height and px under them
local ISSUES = "https://github.com/LimitXR/openmap-wotlk/issues"

StaticPopupDialogs.OPENMAP_REPORT = {
	text = L["Tell us what looks wrong and where, with a screenshot if you can. Copy this address with Ctrl+C:"],
	button1 = OKAY,
	hasEditBox = 1,
	hasWideEditBox = 1,
	maxLetters = 255,
	OnShow = function(self)
		local box = self.wideEditBox or self.editBox
		box:SetText(ISSUES)
		box:SetFocus()
		box:HighlightText()
	end,
	EditBoxOnEscapePressed = function(self) self:GetParent():Hide() end,
	timeout = 0,
	whileDead = 1,
	hideOnEscape = 1,
}

--------------------------------------------------------------------------------
-- what it offers
--------------------------------------------------------------------------------
local TABS = {
	{ "show", L["On the map"], Icon("INV_Misc_Map_01") },
	{ "people", L["NPCs"], Icon("INV_Misc_GroupLooking") },
	{ "gather", L["Gathering"], Icon("Trade_Herbalism") },
	{ "look", L["Look"], Icon("INV_Misc_EngGizmos_30") },
	{ "sizes", L["Sizes and zoom"], Icon("INV_Misc_Spyglass_02") },
	{ "more", L["More"], Icon("INV_Misc_Key_13") },
}

-- a heading { text }, or { label, get, set, id =, icon = }
local function Rows(tab)
	local function Switch(label, key, icon)
		return { label, function() return ns.Get(key) end, function(v) ns.Set(key, v) end, id = key, icon = icon }
	end
	-- one of a setting's choices; unticked, it goes back to `none`
	local function Choice(label, key, value, icon, none, get)
		return { label, function() return (get or ns.Get)(key) == value end, function(v)
			ns.Set(key, v and value or none)
		end, id = key .. "." .. value, icon = icon }
	end
	if tab == "show" then
		local rows = {
			{ L["Places"] },
			Switch(L["Dungeon's map"], "dungeonMap", ns.Points.DUNGEON),
			Switch(L["Boats"], "boats", ns.Points.BOAT),
			Switch(L["Zeppelins"], "zeppelins", ns.Points.ZEPPELIN),
			Switch(L["Flight masters"], "flightMasters", ns.Points.FLIGHT),
			{ L["You and your group"] },
			Switch(L["Your arrow"], "playerArrow", { texture = "Interface\\Minimap\\MinimapArrow" }),
			Switch(L["Party and raid members"], "group", Icon("Spell_Holy_PrayerOfFortitude")),
			{ L["Quests"] },
			Switch(L["Quest log beside the map"], "questLog", Icon("INV_Misc_Book_08")),
		}
		-- (without Questie, those in the log, by what the client knows of them)
		local theirs = ns.Questie.IsHere() or ns.Questie.IsLoaded()
		rows[#rows + 1] = Switch(theirs and L["Questie's quests"] or L["Quests"], "questie",
			{ texture = "Interface\\GossipFrame\\AvailableQuestIcon" })
		-- (those picked in Questie's own menu)
		if theirs then rows[#rows + 1] = Switch(L["Questie's trainers and services"], "questiePlaces", { texture = "Interface\\Minimap\\Tracking\\Class" }) end
		return rows
	elseif tab == "people" then
		local rows, all = {}, ns.Townsfolk.IsHere()
		if all then rows[1] = { L["Services"] } end
		for _, kind in ipairs(ns.Townsfolk.KINDS) do
			if all and kind.key == "alchemy" then rows[#rows + 1] = { L["Profession trainers"] } end
			if kind.key == "spirit" then rows[#rows + 1] = { L["Out in the world"] } end
			if all and kind.key == "class" then rows[#rows + 1] = { L["Trainers"] } end
			if all or kind.own then rows[#rows + 1] = Switch(kind.name, kind.set.key, kind.look) end
		end
		return rows
	elseif tab == "gather" then
		local rows = {}
		for i, t in ipairs(ns.Gather.Types()) do
			if i == 1 then rows[1] = { L["From GatherMate"] } end
			rows[#rows + 1] = Switch(t.name, t.key, t.look)
			rows[#rows].list = t
		end
		return rows
	elseif tab == "look" then
		return {
			{ L["Unexplored areas"] },
			Choice(L["Darken unexplored areas"], "unexplored", "dark", Icon("Spell_Shadow_Twilight"), "show"),
			Choice(L["Hide unexplored areas"], "unexplored", "hide", Icon("Ability_Vanish"), "show"),
			{ L["Style"] },
			Choice("WoW Forever", "style", "forever", Look.OPENMAP, "dark"),
			Choice("ElvUI", "style", "dark", Icon("INV_Misc_EngGizmos_30"), "forever"),
			{ L["The map"] },
			Switch(L["Fade while moving"], "fadeMoving", Icon("Ability_Rogue_Sprint")),
			Switch(L["Zone highlight on hover"], "hoverHighlight", Icon("Spell_Holy_MindVision")),
			Switch(L["Zone levels"], "showLevels", Icon("Spell_ChargePositive")),
			Switch(L["Coordinates"], "showCoords", Icon("INV_Misc_Spyglass_03")),
			Switch(L["Terrain view"], "terrain", Icon("Spell_Nature_FarSight")),
			Switch(L["Caves underground"], "caves", Icon("INV_Pick_02")),
			Switch(L["Place names"], "placeNames", Icon("INV_Misc_Map_01")),
		}
	end
	if tab == "sizes" then return {} end
	local function Key(key)
		return ns.Get(key) or (ns.Open.Rival() and "other" or "openmap")
	end
	return {
		{ L["Reopen map (choose one)"] },
		Choice(L["Center on player"], "openAt", "player", Icon("INV_Misc_Rune_01"), "last"),
		Choice(L["Always remember"], "openAt", "last", Icon("INV_Misc_Rune_01"), "player"),
		{ L["The map key opens"] },
		Choice("OpenMap", "mapAddon", "openmap", Look.OPENMAP, "other", Key),
		Choice(L["The game's map or another addon's"], "mapAddon", "other", Icon("INV_Misc_Map_01"), "openmap", Key),
		{ L["The window"] },
		Switch(L["Lock the map window"], "locked", Icon("INV_Misc_Key_13")),
		{ L["These settings"] },
		Switch(L["Button by the minimap"], "minimapButton", Look.OPENMAP),
	}
end

local function Percent(v) return ("%d%%"):format(v * 100 + 0.5) end
local SLIDERS = {
	{ key = "closest", label = L["Deepest zoom"], icon = Icon("INV_Misc_Spyglass_02"), text = function(v) return ("%dx"):format(v) end, step = 1,
		tip = L["How far in the map zooms, in times the whole-world view. Past about 23 the game's terrain is only enlarged."] },
	{ key = "iconSize", label = L["Icon size"], icon = Icon("INV_Misc_Spyglass_01"), text = Percent, step = 0.05,
		tip = L["The places', people's and Questie's icons and your group's dots on the map at this size."] },
	{ key = "scale", label = L["Map size"], icon = Icon("INV_Misc_Spyglass_03"), text = Percent, step = 0.05,
		tip = L["The whole window at this size, its text and buttons too."] },
	{ key = "arrowSize", label = L["Arrow size"], icon = { texture = "Interface\\Minimap\\MinimapArrow" }, text = Percent, step = 0.05,
		tip = L["Your own arrow on the world map at this size."] },
	{ key = "questText", label = L["Quest text"], icon = Icon("INV_Misc_Book_08"), text = Percent, step = 0.05,
		tip = L["The quest log's letters, beside the map, at this size."] },
	{ key = "menuSize", label = L["Settings size"], icon = Icon("INV_Misc_Wrench_01"), text = Percent, step = 0.05,
		tip = L["This window at this size."] },
	-- (the map shows how it looks while it's held)
	{ key = "movingAlpha", label = L["Map while moving"], icon = Icon("Ability_Rogue_Sprint"), text = Percent, step = 0.05, only = "fadeMoving", tab = "look",
		tip = L["How much of the map there is while you move."], live = function(held) ns.Fade.preview = held end },
}

local kept = {}                              -- the page it's on, its place and the like, kept for the account

--------------------------------------------------------------------------------
-- the buttons on the map's edge
--------------------------------------------------------------------------------
local function Toggle(key) return function() ns.Set(key, not ns.Get(key)) end, function() return ns.Get(key) and "on" or "off" end end
local EDGE = {                               -- from the lowest up
	{ L["Find me"], id = "find", icon = Icon("Ability_Hunter_SniperShot"),
		tip = L["Glide to where you are. Middle-click the map to center on you at the current zoom."],
		more = L["Right-click: %s"]:format(L["toggle follow mode"]),
		run = function(button)
			if button == "RightButton" then Window.Follow(not Window.following) else ns.Search.FindMe() end
		end,
		state = function() return Window.following and "on" or nil end },
	{ L["Quest log"], id = "questLog", icon = Icon("INV_Misc_Book_08"),
		tip = L["Show or hide the quest log beside the map, for more room for the map."] },
	{ L["Fade while moving"], id = "fadeMoving", icon = Icon("Ability_Rogue_Sprint") },
}
for _, e in ipairs(EDGE) do if not e.run then e.run, e.state = Toggle(e.id) end end

local rail = CreateFrame("Frame", nil, Window.area)
rail:SetAllPoints(Window.area)
rail:SetFrameLevel(ns.Layers.top + 9)
rail.buttons = {}
Panel.rail = rail
rail.main = Look.EdgeButton(rail, BUTTON)
Look.Size(rail.main.icon, BUTTON - 10)
rail.main:SetPoint("BOTTOMRIGHT", rail, "BOTTOMRIGHT", -6, LOW)
Look.SetIcon(rail.main.icon, Look.OPENMAP)
rail.main:SetScript("OnClick", function() Panel.SetOpen(not Panel.menu:IsShown()) end)
function rail.main:Tip() Look.Tip(self, "ANCHOR_LEFT", "OpenMap", L["Open the settings: what the map shows, its look and its sizes."]) end

rail.arrow = Look.EdgeButton(rail, BUTTON, ARROW)
Look.Size(rail.arrow.icon, 15, 8)
rail.arrow:SetPoint("BOTTOM", rail.main, "TOP", 0, BETWEEN)
rail.arrow:SetScript("OnClick", function()
	kept.folded = not kept.folded or nil
	Panel.Refresh()
end)
function rail.arrow:Tip() Look.Tip(self, "ANCHOR_LEFT", kept.folded and L["Your buttons"] or L["Fold your buttons away"]) end

for i, e in ipairs(EDGE) do
	local b = Look.EdgeButton(rail, BUTTON)
	b.entry = e
	Look.Size(b.icon, BUTTON - 10)
	Look.SetIcon(b.icon, e.icon)
	b:SetPoint("BOTTOM", i == 1 and rail.arrow or rail.buttons[i - 1], "TOP", 0, BETWEEN)
	b:SetScript("OnClick", function(_, button)
		if button == "RightButton" and not e.more then return end
		e.run(button)
		Panel.Refresh()
		b:Tip()                              -- (it says whether it's on)
	end)
	function b:Tip()
		local state = e.state()
		Look.Tip(self, "ANCHOR_LEFT", e[1], e.tip, e.more and Look.Keys(e.more)
			or state == "on" and L["On: click to turn it off"] or L["Off: click to turn it on"])
	end
	rail.buttons[i] = b
end

local function FillRail()
	for _, b in ipairs(rail.buttons) do
		Show(b, not kept.folded)
		b:Paint(b.entry.state())
	end
	-- (up to unfold them, down to fold them)
	rail.arrow.icon:SetTexture("Interface\\Buttons\\Arrow-" .. (kept.folded and "Up" or "Down") .. "-Up")
	rail.arrow.icon:SetTexCoord(0, 0.9375, kept.folded and 0.4375 or 0.0625, kept.folded and 0.9375 or 0.5625)      -- (only the arrow)
	rail.main:Paint(Panel.menu:IsShown() and "on" or nil)
end

--------------------------------------------------------------------------------
-- the window
--------------------------------------------------------------------------------
local menu = CreateFrame("Frame", "OpenMapMenu", UIParent)
menu:Hide()
Panel.menu = menu
Look.Size(menu, WIDTH, HEIGHT)
menu:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
menu:SetFrameStrata("DIALOG")
menu:SetToplevel(true)
menu:EnableMouse(true)
menu:SetMovable(true)
menu:SetClampedToScreen(true)
menu:RegisterForDrag("LeftButton")
tinsert(UISpecialFrames, "OpenMapMenu")      -- Escape closes it
Look.Ground(menu, 24)
local edge = Look.Metal(menu)
local title = Look.Text(edge, "GameFontNormal", "OpenMap |cff998866" .. (GetAddOnMetadata("OpenMap", "Version") or "") .. "|r")
title:SetPoint("TOP", menu, "TOP", 0, -9)
local close = CreateFrame("Button", nil, edge, "UIPanelCloseButton")
close:SetPoint("TOPRIGHT", menu, "TOPRIGHT", 2, 1)
Look.Close(close)
close:SetScript("OnClick", function() Panel.SetOpen(false) end)

-- (its place is kept in the screen's units, whatever its size)
local function Place()
	local scale = ns.Get("menuSize")
	menu:SetScale(scale)
	menu:ClearAllPoints()
	local p = kept.place
	if type(p) == "table" and ns.IsNumber(p[1], -1e4, 1e4) and ns.IsNumber(p[2], -1e4, 1e4) then
		menu:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", p[1] / scale, p[2] / scale)
	else
		menu:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
	end
end
menu:SetScript("OnDragStart", function() menu:StartMoving() end)
menu:SetScript("OnDragStop", function()
	menu:StopMovingOrSizing()
	menu:SetUserPlaced(false)
	local scale = menu:GetScale()
	kept.place = { menu:GetLeft() * scale, menu:GetTop() * scale }
	Place()
end)

-- the sections, in a strip of their own
local nav = CreateFrame("Frame", nil, menu)
Look.Size(nav, NAV, HEIGHT - TOP - PAD)
nav:SetPoint("TOPLEFT", menu, "TOPLEFT", PAD, -TOP)
Look.Backdrop(nav, Look.BOX, { 0, 0, 0, 0.35 }, { 0.40, 0.29, 0.17, 1 })
Panel.tabs = {}
for i, tab in ipairs(TABS) do
	local b = Look.Section(nav, NAV - 8, tab[2], tab[3])
	b.key = tab[1]
	b:SetScript("OnClick", function()
		kept.tab = tab[1]
		PlaySound("igCharacterInfoTab")
		Panel.scroll.bar:SetValue(0)
		Panel.Refresh()
	end)
	Panel.tabs[i] = b
end
-- what isn't a setting, at its foot
Panel.report = Window.Button(nav, L["Report a problem"], function() StaticPopup_Show("OPENMAP_REPORT") end)
Panel.report:SetPoint("BOTTOM", nav, "BOTTOM", 0, 8)
Panel.blizzard = Window.Button(nav, L["Blizzard map"], function()
	Panel.SetOpen(false)
	ns.Open.Blizzard()
end)
Panel.blizzard:SetPoint("BOTTOM", Panel.report, "TOP", 0, 6)
for _, b in ipairs({ Panel.report, Panel.blizzard }) do b:SetWidth(NAV - 16) end

-- a page: its name, and under it what's in it, which scrolls if it doesn't fit
local name = Look.Text(menu, "GameFontNormalLarge")
name:SetPoint("TOPLEFT", nav, "TOPRIGHT", PAD, -4)
Look.Dress(function() name:SetTextColor(unpack(Look.HEAD)) end)
local under = Look.Rule(menu)
under:SetPoint("TOPLEFT", nav, "TOPRIGHT", PAD, -HEAD + 6)
under:SetWidth(PAGE + 14)
local scroll = Look.Scroll(menu, PAGE, HEIGHT - TOP - HEAD - PAD)
scroll:SetPoint("TOPLEFT", nav, "TOPRIGHT", PAD, -HEAD)
Panel.scroll = scroll
local body = scroll.body

local heads, boxes = {}, {}
Panel.boxes = boxes

local function Heading(n)
	local h = Look.Text(body, "GameFontNormal")
	Look.Dress(function() h:SetTextColor(unpack(Look.HEAD)) end)
	h.rule = Look.Rule(body)
	h.rule:SetPoint("LEFT", h, "RIGHT", 6, 0)
	heads[n] = h
	return h
end

local function Row(width)
	local box = Look.CheckBox(body)
	box:SetScript("OnClick", function()
		box.row[3](box:GetChecked() and true or false)
		Panel.Refresh()
	end)
	box.icon = box:CreateTexture(nil, "ARTWORK")
	Look.Size(box.icon, 16)
	box.icon:SetPoint("LEFT", box, "RIGHT", 4, 0)
	box.label = Look.Text(box, "GameFontHighlight")
	box.label:SetPoint("LEFT", box.icon, "RIGHT", 6, 0)
	-- the whole line clicks the box
	box.hit = CreateFrame("Button", nil, box)
	Look.Size(box.hit, width, ROW)
	box.hit:SetPoint("LEFT", box, "RIGHT", 2, 0)
	box.hit:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
	box.hit:SetScript("OnClick", function() box:Click() end)
	return box
end

local function Box(n)
	local box = Row(COL - 46)
	-- (opens the list of what there is of its kind)
	box.more = Look.Expander(box)
	box.more:SetPoint("LEFT", box, "LEFT", COL - 20, 0)
	box.more:SetScript("OnClick", function()
		kept.list = not box.more.open and box.row.list.key or nil
		Panel.Refresh()
	end)
	function box.more:Tip() Look.Tip(self, "ANCHOR_RIGHT", self.open and L["Close the list"] or L["Pick them one by one"]) end
	boxes[n] = box
	return box
end

-- one herb, vein or the like, in the list under their kinds
local picks = {}
Panel.picks = picks
local ACROSS = 3
local PICK = (PAGE - (ACROSS - 1) * GAP) / ACROSS
local function Pick(n)
	local box = Row(PICK - 24)
	box.label:SetWidth(PICK - 50)
	box.label:SetHeight(14)                  -- (a long name is cut, not put on two lines)
	box.hit:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	box.hit:SetScript("OnClick", function(_, button)
		if button ~= "RightButton" then return box:Click() end
		ns.Gather.Only(box.of, box.id)
		Panel.Refresh()
	end)
	box.hit:SetScript("OnEnter", function()
		Look.Tip(box.hit, "ANCHOR_RIGHT", box.row[1], Look.Keys(L["Right-click: only this one, or all of them again"]))
	end)
	box.hit:SetScript("OnLeave", Look.NoTip)
	picks[n] = box
	return box
end

-- the open kind's, from `from` px down the page; how much room they take
local function FillPicks(from, t)
	local ids = t and ns.Gather.Saved(t.type) or {}
	local down = math.ceil(#ids / ACROSS)
	for i, id in ipairs(ids) do
		local box = picks[i] or Pick(i)
		box.of, box.id = t, id
		box.row = { ns.Gather.Name(t.type, id), nil, function(on) ns.Gather.Show(t, id, on) end }
		box:ClearAllPoints()
		box:SetPoint("TOPLEFT", body, "TOPLEFT", math.floor((i - 1) / down) * (PICK + GAP), from - (i - 1) % down * ROW)
		box:SetChecked(ns.Get(t.key) and ns.Gather.Shows(id))
		Look.SetIcon(box.icon, ns.Gather.Look(t.type, id))
		box.label:SetText(box.row[1])
		box:Show()
	end
	for i = #ids + 1, #picks do picks[i]:Hide() end
	return down * ROW
end

-- the sliders, on the page each is for
Panel.sliderRows = {}
for i, spec in ipairs(SLIDERS) do
	spec.lo, spec.hi = ns.Range(spec.key)
	Panel.sliderRows[i] = Look.Slider(body, COL, spec)
end
Panel.defaults = Window.Button(body, L["Defaults"], function()
	for _, spec in ipairs(SLIDERS) do ns.Reset(spec.key) end
	Panel.Refresh()
end)
Panel.place = Window.Button(body, L["Reset size and place"], function()
	kept.place = nil
	Window.Reset()
	Place()
end)
Panel.place:SetPoint("RIGHT", Panel.defaults, "LEFT", -6, 0)

local function Note(text)
	local note = Look.Text(body, "GameFontHighlight", text)
	note:SetWidth(PAGE - 4)
	note:SetJustifyH("LEFT")
	return note
end
Panel.note = Note(L["The rest are in the OpenMap_Places folder: put it beside OpenMap's."])
Panel.empty = Note(L["GatherMate has nothing saved yet. In its options, under Import Data, tick what you want and import it."])

-- the sections there's something for, one under the other; the one that's open
local function FillNav()
	local y, tab = -4, TABS[1]
	for i, b in ipairs(Panel.tabs) do
		Show(b, b.key ~= "gather" or ns.Gather.IsHere())
		if b:IsShown() then
			b:SetPoint("TOPLEFT", nav, "TOPLEFT", 4, y)
			y = y - 30
			if kept.tab == b.key then tab = TABS[i] end
		end
	end
	for _, b in ipairs(Panel.tabs) do b:Select(b.key == tab[1]) end
	name:SetText(tab[2])
	return tab[1]
end

-- that page's sliders, `down` px down it; how much room they take
local function FillSliders(tab, down)
	local n = 0
	for i, row in ipairs(Panel.sliderRows) do
		local spec = SLIDERS[i]
		Show(row, (spec.tab or "sizes") == tab and (not spec.only or ns.Get(spec.only)))
		if row:IsShown() then
			row:SetPoint("TOPLEFT", body, "TOPLEFT", n % 2 * (COL + GAP), -down - math.floor(n / 2) * 54)
			row:Fill()
			n = n + 1
		end
	end
	local tall = math.ceil(n / 2) * 54
	for _, b in ipairs({ Panel.defaults, Panel.place }) do Show(b, tab == "sizes") end
	if tab == "sizes" then
		Panel.defaults:SetPoint("TOPRIGHT", body, "TOPRIGHT", -4, -down - tall - 6)
		tall = tall + 30
	end
	return tall
end

local function FillMenu()
	local tab = FillNav()
	-- whole sections down two columns, the next always where there's most room
	local at, nh, nb, col = { 0, 0 }, 0, 0, 1
	local open                               -- the kind whose list is open: none until one's picked
	for _, row in ipairs(Rows(tab)) do
		if not row[2] then
			col = at[2] < at[1] and 2 or 1
			if at[col] > 0 then at[col] = at[col] + 10 end
			nh = nh + 1
			local h = heads[nh] or Heading(nh)
			h:ClearAllPoints()
			h:SetPoint("TOPLEFT", body, "TOPLEFT", 2 + (col - 1) * (COL + GAP), -at[col] - 2)
			h:SetText(row[1])
			h.rule:SetWidth(math.max(1, COL - 10 - h:GetStringWidth()))
			h:Show()
			h.rule:Show()
			at[col] = at[col] + HEADING - 10
		else
			nb = nb + 1
			local box = boxes[nb] or Box(nb)
			box.row = row
			box:ClearAllPoints()
			box:SetPoint("TOPLEFT", body, "TOPLEFT", (col - 1) * (COL + GAP), -at[col])
			box:SetChecked(row[2]())
			Look.SetIcon(box.icon, row.icon)
			box.label:SetText(row[1])
			local any = row.list and #ns.Gather.Saved(row.list.type) > 0
			if any and not open and kept.list == row.list.key then open = row.list end
			Show(box.more, any)
			box.more:Set(any and open == row.list)
			box:Show()
			at[col] = at[col] + ROW
		end
	end
	for i = nh + 1, #heads do
		heads[i]:Hide()
		heads[i].rule:Hide()
	end
	for i = nb + 1, #boxes do boxes[i]:Hide() end
	local height = math.max(at[1], at[2]) + 10
	local some = false
	if tab == "gather" then for _, t in ipairs(ns.Gather.Types()) do some = some or #ns.Gather.Saved(t.type) > 0 end end
	Show(Panel.note, tab == "people" and not ns.Townsfolk.IsHere())
	Show(Panel.empty, tab == "gather" and not some)
	for _, note in ipairs({ Panel.note, Panel.empty }) do
		if note:IsShown() then
			note:SetPoint("TOPLEFT", body, "TOPLEFT", 2, -height)
			height = height + 36
		end
	end
	height = height + FillPicks(-height, open)
	height = height + FillSliders(tab, height)
	scroll:Fit(height)
end

function Panel.Refresh()
	if menu:IsShown() then FillMenu() end
	if Window.IsOpen() then FillRail() end
end

function Panel.SetOpen(on)
	if on then
		Place()
		menu:Show()
	else
		menu:Hide()
	end
	Panel.Refresh()
end
-- (Escape closes it too)
menu:SetScript("OnHide", function() if Window.IsOpen() then FillRail() end end)

ns.OnLoaded(function()
	kept = ns.Kept("menu")
	-- (until 0.3.9 buttons were picked for the map, and it opened with it)
	kept.favorites, kept.pos, kept.open = nil, nil, nil
end)
Window.OnOpened(Panel.Refresh)
ns.OnSetting("menuSize", Place)
for _, key in ipairs({ "questLog", "terrain", "unexplored", "questie", "style", "fadeMoving", "minimapButton" }) do
	ns.OnSetting(key, function() Panel.Refresh() end)
end
