-- The menu (upstream's Map/Panel.lua): the OpenMap tab on the map's edge opens a floating panel with the actions, the
-- checklist of what the map shows in four tabs, and the sliders. A star on an action or a setting puts it on the
-- map as a tab of its own, up from the OpenMap tab; the arrow between folds them away.

local _, ns = ...
local L = ns.L

local Panel = {}
ns.Panel = Panel

local Window, Look = ns.Window, ns.Look
local Icon, Show = Look.Icon, Look.Show
local WIDTH, PAD, GAP = 640, 16, 16
local COL = (WIDTH - 2 * PAD - GAP) / 2
local TILE, ROW, HEADING = 68, 22, 32
local TAB, FAV, BETWEEN = 38, 32, 6          -- the OpenMap tab's size, a favourite's, and px between them
local STAR = "Interface\\TargetingFrame\\UI-RaidTargetingIcon_1"
local ISSUES = "https://github.com/LimitXR/openmap-wotlk/issues"
local START = { "find", "questLog" }         -- the first favourites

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
-- { label, id =, icon =, tip =, run = fn(button), lit = fn }
local ACTIONS = {
	{ L["Find me"], id = "find", icon = Icon("Ability_Hunter_SniperShot"),
		tip = L["Glide to where you are. Middle-click the map to center on you at the current zoom."],
		more = L["Right-click: %s"]:format(L["toggle follow mode"]),
		run = function(button)
			if button == "RightButton" then Window.Follow(not Window.following) else ns.Search.FindMe() end
		end,
		lit = function() return Window.following end },
	{ L["Quest log"], id = "questLog", icon = Icon("INV_Misc_Book_08"),
		tip = L["Show or hide the quest log beside the map, for more room for the map."],
		run = function() ns.Set("questLog", not ns.Get("questLog")) end, lit = function() return ns.Get("questLog") end },
	{ L["Full screen"], id = "full", icon = Icon("INV_Misc_Spyglass_03"), tip = L["The map over the whole screen, or in its window."],
		run = function() Window.SetFull(not Window.IsFull()) end, lit = function() return Window.IsFull() end },
	{ L["Blizzard map"], id = "blizzard", icon = Icon("INV_Misc_Map_01"), tip = L["Close this map and open the game's own."],
		run = function() ns.Open.Blizzard() end },
	{ L["Report a problem"], id = "report", icon = Icon("INV_Misc_Note_01"), tip = L["Where to tell us about something that looks wrong."],
		run = function() StaticPopup_Show("OPENMAP_REPORT") end },
}

local TABS = { { "show", L["On the map"] }, { "people", L["NPCs"] }, { "look", L["Look"] }, { "more", L["More"] } }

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
	-- (the map shows how it looks while it's held)
	{ key = "movingAlpha", label = L["Map while moving"], icon = Icon("Ability_Rogue_Sprint"), text = Percent, step = 0.05, only = "fadeMoving",
		tip = L["How much of the map there is while you move."], live = function(held) ns.Fade.preview = held end },
}

--------------------------------------------------------------------------------
-- the favourites, kept for the account with the menu's place
--------------------------------------------------------------------------------
local kept = {}
local function Find(id)
	for i, f in ipairs(kept.favorites or {}) do if f == id then return i end end
end

local function Star(id)
	local at = Find(id)
	if at then table.remove(kept.favorites, at) else table.insert(kept.favorites, id) end
	Panel.Refresh()
end

local function Entries()
	local byId = {}
	for _, tab in ipairs(TABS) do
		for _, row in ipairs(Rows(tab[1])) do if row.id then byId[row.id] = row end end
	end
	for _, a in ipairs(ACTIONS) do byId[a.id] = a end
	return byId
end

local function State(e)
	if e.run then return e.lit and e.lit() and "on" or nil end
	return e[2]() and "on" or "off"
end

local function Use(e, button)
	if e.run then e.run(button) else e[3](not e[2]()) end
	Panel.Refresh()
end

local function MakeStar(parent)
	local star = CreateFrame("Button", nil, parent)
	Look.Size(star, 14)
	star.icon = star:CreateTexture(nil, "OVERLAY")
	star.icon:SetAllPoints(star)
	star.icon:SetTexture(STAR)
	star:SetScript("OnClick", function() Star(star.id) end)
	star:SetScript("OnEnter", function()
		star.icon:SetAlpha(1)
		Look.Tip(star, "ANCHOR_RIGHT", Find(star.id) and L["Take this button off the map"] or L["Put this on the map as a button"])
	end)
	star:SetScript("OnLeave", function()
		star:Set(star.id)
		Look.NoTip()
	end)
	function star:Set(id)
		self.id = id
		local lit = Find(id)
		self.icon:SetDesaturated(not lit and 1 or nil)
		self.icon:SetAlpha(lit and 1 or 0.35)
	end
	return star
end

--------------------------------------------------------------------------------
-- the tabs on the map's edge
--------------------------------------------------------------------------------
local rail = CreateFrame("Frame", nil, Window.area)
rail:SetAllPoints(Window.area)
rail:SetFrameLevel(ns.Layers.top + 9)
rail.favs = {}
Panel.rail = rail
rail.main = Look.EdgeTab(rail, TAB)
rail.main:SetPoint("BOTTOMRIGHT", rail, "BOTTOMRIGHT", 0, 48)
Look.SetIcon(rail.main.icon, Look.OPENMAP)
rail.main:SetScript("OnClick", function() Panel.SetOpen(not Panel.menu:IsShown()) end)
rail.main:SetScript("OnEnter", function()
	Look.Tip(rail.main, "ANCHOR_LEFT", "OpenMap", L["Find me, the quest log, report a problem, and what the map shows."])
end)
rail.main:SetScript("OnLeave", Look.NoTip)

rail.arrow = CreateFrame("Button", nil, rail)
Look.Size(rail.arrow, 22, 14)
rail.arrow:SetPoint("BOTTOM", rail.main, "TOP", 0, 3)
rail.arrow.icon = rail.arrow:CreateTexture(nil, "ARTWORK")
Look.Size(rail.arrow.icon, 22, 14)
rail.arrow.icon:SetPoint("CENTER", rail.arrow, "CENTER", 0, 0)
rail.arrow:SetScript("OnClick", function()
	kept.folded = not kept.folded
	Panel.Refresh()
end)
rail.arrow:SetScript("OnEnter", function()
	Look.Tip(rail.arrow, "ANCHOR_LEFT", kept.folded and L["Your buttons"] or L["Fold your buttons away"],
		L["The stars in the OpenMap menu put buttons here; Shift-right-click one to take it off."])
end)
rail.arrow:SetScript("OnLeave", Look.NoTip)

local function Tab(i)
	local b = Look.EdgeTab(rail, FAV)
	b:SetScript("OnClick", function(_, button)
		if button == "RightButton" and IsShiftKeyDown() then return Star(b.entry.id) end
		if button == "RightButton" and not b.entry.more then return end
		Use(b.entry, button)
		if not b.entry.run then b:Tip() end      -- (it says whether it's on)
	end)
	function b:Tip()
		local e = b.entry
		Look.Tip(b, "ANCHOR_LEFT", e[1], e.tip or State(e) == "on" and L["On: click to turn it off"] or L["Off: click to turn it on"],
			e.more and Look.Keys(e.more), Look.Keys(L["Shift-right-click: take it off the map"]))
	end
	b:SetScript("OnEnter", b.Tip)
	b:SetScript("OnLeave", Look.NoTip)
	rail.favs[i] = b
	return b
end

local function FillRail()
	local byId, n = Entries(), 0
	local y = 48 + TAB + 3 + 14 + 6
	if not kept.folded then
		for _, id in ipairs(kept.favorites or {}) do
			if byId[id] and y + FAV < Window.view.h - 50 then
				n = n + 1
				local b = rail.favs[n] or Tab(n)
				b.entry = byId[id]
				Look.SetIcon(b.icon, b.entry.icon)
				Look.Light(b, State(b.entry))
				b:ClearAllPoints()
				b:SetPoint("BOTTOMRIGHT", rail, "BOTTOMRIGHT", 0, y)
				b:Show()
				y = y + FAV + BETWEEN
			end
		end
	end
	for i = n + 1, #rail.favs do rail.favs[i]:Hide() end
	-- (the scroll bar's arrows, cut to the arrow: up to unfold them, down to fold them)
	rail.arrow.icon:SetTexture("Interface\\Buttons\\UI-ScrollBar-Scroll" .. (kept.folded and "Up" or "Down") .. "Button-Up")
	rail.arrow.icon:SetTexCoord(0.2, 0.8, 0.3, 0.7)
	Show(rail.arrow, #(kept.favorites or {}) > 0)
	Look.Light(rail.main, Panel.menu:IsShown() and "on" or nil)
end

--------------------------------------------------------------------------------
-- the panel
--------------------------------------------------------------------------------
local menu = CreateFrame("Frame", "OpenMapMenu", Window.frame)
menu:Hide()
Panel.menu = menu
menu:SetWidth(WIDTH)
menu:SetFrameStrata("DIALOG")
menu:EnableMouse(true)
menu:SetMovable(true)
menu:SetClampedToScreen(true)
menu:RegisterForDrag("LeftButton")
Look.Ground(menu, 24)
local edge = Look.Metal(menu)
local title = Look.Text(edge, "GameFontNormal", "OpenMap |cff998866" .. (GetAddOnMetadata("OpenMap", "Version") or "") .. "|r")
title:SetPoint("TOP", menu, "TOP", 0, -9)
local close = CreateFrame("Button", nil, edge, "UIPanelCloseButton")
close:SetPoint("TOPRIGHT", menu, "TOPRIGHT", 2, 1)
Look.Close(close)
close:SetScript("OnClick", function() Panel.SetOpen(false) end)

local function Place()
	menu:ClearAllPoints()
	local p = kept.pos
	if type(p) == "table" and ns.IsNumber(p[1], -1e4, 1e4) and ns.IsNumber(p[2], -1e4, 1e4) then
		menu:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", p[1], p[2])
	else
		menu:SetPoint("BOTTOMRIGHT", rail.main, "BOTTOMLEFT", -14, -30)
	end
end
menu:SetScript("OnDragStart", function() menu:StartMoving() end)
menu:SetScript("OnDragStop", function()
	menu:StopMovingOrSizing()
	menu:SetUserPlaced(false)
	kept.pos = { menu:GetLeft(), menu:GetTop() }
	Place()
end)

-- the actions
local tiles = {}
Panel.tiles = tiles
local y = -36
local across = (WIDTH - 2 * PAD - 6 * (#ACTIONS - 1)) / #ACTIONS
for i, e in ipairs(ACTIONS) do
	local t = Look.Tile(menu, across, TILE, 26)
	t:SetPoint("TOPLEFT", menu, "TOPLEFT", PAD + (i - 1) * (across + 6), y)
	t.entry = e
	Look.SetIcon(t.icon, e.icon)
	t:Name(e[1])
	t:SetScript("OnClick", function(_, button) if button == "LeftButton" or e.more then Use(e, button) end end)
	t:SetScript("OnEnter", function() Look.Tip(t, "ANCHOR_TOP", e[1], e.tip, e.more and Look.Keys(e.more)) end)
	t:SetScript("OnLeave", Look.NoTip)
	t.star = MakeStar(t)
	t.star:SetPoint("TOPRIGHT", t, "TOPRIGHT", -3, -3)
	tiles[i] = t
end
y = y - TILE - 12

-- the tabs, a rule under them
Panel.tabs = {}
local x = PAD
for i, tab in ipairs(TABS) do
	local b = Look.Tab(menu, tab[2])
	b.key = tab[1]
	b:SetPoint("TOPLEFT", menu, "TOPLEFT", x, y)
	b:SetScript("OnClick", function()
		kept.tab = tab[1]
		PlaySound("igCharacterInfoTab")
		Panel.Refresh()
	end)
	Panel.tabs[i] = b
	x = x + b:GetWidth() + 2
end
y = y - 24
local under = Look.Rule(menu)
under:SetPoint("TOPLEFT", menu, "TOPLEFT", PAD, y)
under:SetWidth(WIDTH - 2 * PAD)
local top = y - 12

local heads, boxes = {}, {}
Panel.boxes = boxes

local function Heading(n)
	local h = Look.Text(menu, "GameFontNormal")
	Look.Dress(function() h:SetTextColor(unpack(Look.HEAD)) end)
	h.rule = Look.Rule(menu)
	h.rule:SetPoint("LEFT", h, "RIGHT", 6, 0)
	heads[n] = h
	return h
end

local function Box(n)
	local box = Look.CheckBox(menu)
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
	Look.Size(box.hit, COL - 42, ROW)
	box.hit:SetPoint("LEFT", box, "RIGHT", 2, 0)
	box.hit:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
	box.hit:SetScript("OnClick", function() box:Click() end)
	box.star = MakeStar(box)
	box.star:SetPoint("LEFT", box, "LEFT", COL - 16, 0)
	boxes[n] = box
	return box
end

local sliders = CreateFrame("Frame", nil, menu)
sliders:SetWidth(WIDTH - 2 * PAD)
Panel.sliders, Panel.sliderRows = sliders, {}
local detail = Look.Text(sliders, "GameFontNormal", L["Detail"])
Look.Dress(function() detail:SetTextColor(unpack(Look.HEAD)) end)
detail:SetPoint("TOPLEFT", sliders, "TOPLEFT", 2, 0)
local along = Look.Rule(sliders)
along:SetPoint("LEFT", detail, "RIGHT", 6, 0)
along:SetWidth(WIDTH - 2 * PAD - detail:GetStringWidth() - 10)
for i, spec in ipairs(SLIDERS) do
	spec.lo, spec.hi = ns.Range(spec.key)
	Panel.sliderRows[i] = Look.Slider(sliders, COL, spec)
end
Panel.defaults = Window.Button(sliders, L["Defaults"], function()
	for _, spec in ipairs(SLIDERS) do ns.Reset(spec.key) end
	Panel.Refresh()
end)
Panel.defaults:SetPoint("BOTTOMRIGHT", sliders, "BOTTOMRIGHT", 0, 0)
local place = Window.Button(sliders, L["Reset size and place"], function()
	kept.pos = nil
	Window.Reset()
	Place()
end)
place:SetPoint("RIGHT", Panel.defaults, "LEFT", -6, 0)

local hint = Look.Text(menu, "GameFontDisableSmall", L["A star puts that action or setting on the map as a button of its own."])
hint:SetPoint("BOTTOMLEFT", menu, "BOTTOMLEFT", PAD, 15)

-- (under both columns: it's wider than one)
local note = Look.Text(menu, "GameFontHighlight", L["The rest are in the OpenMap_Places folder: put it beside OpenMap's."])
note:SetWidth(WIDTH - 2 * PAD - 4)
note:SetJustifyH("LEFT")
Panel.note = note

local function FillMenu()
	local tab = TABS[1][1]
	for _, t in ipairs(TABS) do if kept.tab == t[1] then tab = t[1] end end
	for _, b in ipairs(Panel.tabs) do b:Select(b.key == tab) end
	for _, t in ipairs(tiles) do
		Look.Light(t, State(t.entry))
		t.star:Set(t.entry.id)
	end
	-- whole sections down two columns, the next always where there's most room
	local at, nh, nb, col = { 0, 0 }, 0, 0, 1
	for _, row in ipairs(Rows(tab)) do
		if not row[2] then
			col = at[2] < at[1] and 2 or 1
			nh = nh + 1
			local h = heads[nh] or Heading(nh)
			h:ClearAllPoints()
			h:SetPoint("TOPLEFT", menu, "TOPLEFT", PAD + 2 + (col - 1) * (COL + GAP), top - at[col] - 2)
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
			box:SetPoint("TOPLEFT", menu, "TOPLEFT", PAD + (col - 1) * (COL + GAP), top - at[col])
			box:SetChecked(row[2]())
			Look.SetIcon(box.icon, row.icon)
			box.label:SetText(row[1])
			box.star:Set(row.id)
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
	Show(note, tab == "people" and not ns.Townsfolk.IsHere())
	if note:IsShown() then
		note:SetPoint("TOPLEFT", menu, "TOPLEFT", PAD + 2, top - height)
		height = height + 24
	end
	Show(sliders, tab == "look")
	if tab == "look" then
		sliders:ClearAllPoints()
		sliders:SetPoint("TOPLEFT", menu, "TOPLEFT", PAD, top - height)
		local n = 0
		for i, row in ipairs(Panel.sliderRows) do
			local only = SLIDERS[i].only
			Look.Show(row, not only or ns.Get(only))
			if row:IsShown() then
				row:SetPoint("TOPLEFT", sliders, "TOPLEFT", n % 2 * (COL + GAP), -22 - math.floor(n / 2) * 48)
				row:Fill()
				n = n + 1
			end
		end
		-- (the buttons beside the last, or under two)
		sliders:SetHeight(22 + math.ceil(n / 2) * 48 + (n % 2 == 0 and 24 or 4))
		height = height + sliders:GetHeight() + 8
	end
	menu:SetHeight(height - top + 34)
end

function Panel.Refresh()
	if menu:IsShown() then FillMenu() end
	FillRail()
end

function Panel.SetOpen(on)
	kept.open = on and true or nil
	if on then
		Place()
		menu:Show()
	else
		menu:Hide()
	end
	Panel.Refresh()
end

ns.OnLoaded(function()
	kept = ns.Kept("menu")
	if type(kept.favorites) ~= "table" then kept.favorites = { unpack(START) } end
	local seen, byId = {}, Entries()
	for i = #kept.favorites, 1, -1 do
		local id = kept.favorites[i]
		if type(id) ~= "string" or seen[id] or (not byId[id] and id ~= "questie" and id ~= "questiePlaces" and not id:find("^folk_")) then table.remove(kept.favorites, i) else seen[id] = true end
	end
end)
Window.OnOpened(function() Panel.SetOpen(kept.open) end)
local stale = false
Window.OnChanged(function() stale = true end)
Window.OnTick(function()
	if stale then
		stale = false
		Panel.Refresh()
	end
end)
for _, key in ipairs({ "questLog", "terrain", "unexplored", "questie", "style", "fadeMoving" }) do
	ns.OnSetting(key, function() if Window.IsOpen() then Panel.Refresh() end end)
end
