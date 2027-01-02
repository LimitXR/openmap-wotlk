-- The first time the addon's there: a window that goes through the choices most people want to make, a step at a time, each with
-- what it'd be anyway already ticked. They're the settings' own (Panel.lua), set as they're ticked. /openmap welcome opens it again.

local _, ns = ...
local L = ns.L

local Welcome = {}
ns.Welcome = Welcome

local Window, Look, Panel = ns.Window, ns.Look, ns.Panel
local WIDTH, HEIGHT, PAD, GAP = 620, 510, 24, 16
local PAGE = WIDTH - 2 * PAD
local COL = (PAGE - GAP) / 2
local ROW, HEADING, FROM = 22, 22, 96        -- a row's height, a heading's, and px over the rows
local WHITE = "Interface\\Buttons\\WHITE8X8"
local S = Panel.SECTIONS

-- section: what's ticked in it; only: whether there's anything to ask
local STEPS = {
	{ id = "style", title = L["Welcome to OpenMap"], text = L["A few choices to begin with: you can change them all later, in the settings. First, which style do you like?"], section = S.style },
	{ id = "map", title = L["The map"], text = L["What the map shows, and how."], section = S.map },
	{ id = "buttons", title = L["Buttons on the map"], text = L["The corner of the map its buttons go in."], section = S.buttons },
	{ id = "places", title = L["Places"], text = L["What's marked on the map."], section = S.places },
	{ id = "people", title = L["NPCs"], text = L["Who's marked on the map. Most people only want a few."], section = S.people },
	{ id = "gather", title = L["Gathering"], text = L["You have GatherMate: which of what it's saved do you want on the map?"],
		also = function() return not ns.Gather.Any() and L["GatherMate has nothing saved yet. In its options, under Import Data, tick what you want and import it."] end, section = S.gather },
	{ id = "more", title = L["More"], text = L["And the last few."], section = function()
		local rows = { { L["Reopen map (choose one)"] } }
		for _, row in ipairs(S.reopen()) do rows[#rows + 1] = row end
		rows[#rows + 1] = { L["The window"] }
		for _, part in ipairs({ S.window(), S.minimap() }) do rows[#rows + 1] = part[1] end
		return rows
	end },
}

--------------------------------------------------------------------------------
-- the window
--------------------------------------------------------------------------------
local frame = CreateFrame("Frame", "OpenMapWelcome", UIParent)
frame:Hide()
Welcome.frame = frame
Look.Size(frame, WIDTH, HEIGHT)
frame:SetPoint("CENTER", UIParent, "CENTER", 0, 30)
frame:SetFrameStrata("DIALOG")
frame:SetToplevel(true)
frame:EnableMouse(true)
frame:SetMovable(true)
frame:SetClampedToScreen(true)
frame:RegisterForDrag("LeftButton")
frame:SetScript("OnDragStart", function() frame:StartMoving() end)
frame:SetScript("OnDragStop", function()
	frame:StopMovingOrSizing()
	frame:SetUserPlaced(false)
end)
Look.Ground(frame, 24)
local edge = Look.Metal(frame)
local bar = Look.Text(edge, "GameFontNormal", "OpenMap")
bar:SetPoint("TOP", frame, "TOP", 0, -9)
local close = CreateFrame("Button", nil, edge, "UIPanelCloseButton")
close:SetPoint("TOPRIGHT", frame, "TOPRIGHT", 2, 1)
Look.Close(close)
Welcome.close = close

local title = Look.Text(frame, "GameFontNormalLarge")
title:SetPoint("TOPLEFT", frame, "TOPLEFT", PAD, -40)
Look.Dress(function() title:SetTextColor(unpack(Look.HEAD)) end)
local text = Look.Text(frame, "GameFontHighlight")
text:SetPoint("TOPLEFT", title, "BOTTOMLEFT", 0, -8)
text:SetWidth(PAGE)
Welcome.title = title

local heads, boxes, steps = {}, {}, {}
Welcome.boxes = boxes
local at = 1                                 -- the step it's on, of those there are

local function Step() return steps[at] end
local function Refresh()
	Welcome.Fill()
	Panel.Refresh()
end

-- over, however it ends: it isn't shown again
local function Finish()
	ns.Kept("welcome").pending = nil
	frame:Hide()
end
close:SetScript("OnClick", Finish)

--------------------------------------------------------------------------------
-- the styles, each as a little window in it, whichever's on
--------------------------------------------------------------------------------
local cards = {}
Welcome.cards = cards
local CARD, TALL = COL, 190
local LOOKS = {
	forever = { file = "Interface\\AchievementFrame\\UI-Achievement-Parchment-Horizontal-Desaturated", fill = { 0.42, 0.37, 0.32 }, bar = { 0.32, 0.20, 0.12 },
		edge = { 0.72, 0.5, 0.32 }, ink = { 1, 0.82, 0 }, lit = { 0.72, 0.5, 0.32 } },
	dark = { file = WHITE, fill = { 0.06, 0.06, 0.07 }, bar = { 0.10, 0.10, 0.115 }, edge = { 0, 0, 0 }, ink = { 0.95, 0.95, 0.95 }, lit = Look.ACCENT },
}
local function Card(i, row)
	local look = LOOKS[row.id:match("%.(.+)$")]
	local card = CreateFrame("Button", nil, frame)
	Look.Size(card, CARD, TALL + 34)
	card:SetPoint("TOPLEFT", frame, "TOPLEFT", PAD + (i - 1) * (CARD + GAP), -FROM - 14)
	local function Part(layer, file, colour, x, y, w, h)
		local tex = card:CreateTexture(nil, layer)
		tex:SetTexture(file)
		tex:SetVertexColor(colour[1], colour[2], colour[3])
		tex:SetPoint("TOPLEFT", card, "TOPLEFT", x, -y)
		Look.Size(tex, w, h)
		return tex
	end
	card.ring = Part("BACKGROUND", WHITE, Look.LIT, 0, 0, CARD, TALL)
	Part("BORDER", WHITE, look.edge, 3, 3, CARD - 6, TALL - 6)
	Part("ARTWORK", look.file, look.fill, 5, 5, CARD - 10, TALL - 10)
	Part("OVERLAY", WHITE, look.bar, 5, 5, CARD - 10, 20)
	card.lit = Part("OVERLAY", WHITE, look.lit, 14, 36, 84, 18)
	local name = Look.Text(card, "GameFontNormal", "OpenMap")
	name:SetPoint("TOP", card, "TOP", 0, -9)
	name:SetTextColor(unpack(look.ink))
	for n, line in ipairs({ L["Places"], L["NPCs"], L["Sizes and zoom"] }) do
		local said = Look.Text(card, "GameFontHighlightSmall", line)
		said:SetPoint("TOPLEFT", card, "TOPLEFT", 20, -40 - (n - 1) * 24)
		if n > 1 then said:SetTextColor(unpack(look.ink)) end
	end
	for n, line in ipairs({ L["Boats"], L["Zeppelins"], L["Flight masters"], L["Portals"] }) do
		Part("OVERLAY", WHITE, look.lit, 122, 41 + (n - 1) * 24, 9, 9)
		local said = Look.Text(card, "GameFontHighlightSmall", line)
		said:SetPoint("TOPLEFT", card, "TOPLEFT", 138, -40 - (n - 1) * 24)
	end
	card.name = Look.Text(card, "GameFontNormalLarge", row[1])
	card.name:SetPoint("BOTTOM", card, "BOTTOM", 0, 6)
	card:SetScript("OnClick", function()
		card.row[3](true)
		Refresh()
	end)
	cards[i] = card
	return card
end

local function FillCards(rows)
	for i, row in ipairs(rows) do
		local card = cards[i] or Card(i, row)
		local on = row[2]()
		card.row = row
		card.ring:SetVertexColor(unpack(Look.IsDark() and Look.ACCENT or Look.LIT))
		Look.Show(card.ring, on)
		card.lit:SetVertexColor(unpack(LOOKS[row.id:match("%.(.+)$")].lit))      -- (ElvUI's own colour is known once it's loaded)
		card.name:SetTextColor(unpack(on and { 1, 1, 1 } or { 0.55, 0.55, 0.55 }))
		card:Show()
	end
end

--------------------------------------------------------------------------------
-- the other steps: rows, in two columns where they've headings
--------------------------------------------------------------------------------
local function FillRows(rows)
	local down, col, nh, nb = { 0, 0 }, 1, 0, 0
	for _, row in ipairs(rows) do
		if not row[2] then
			col = down[2] < down[1] and 2 or 1
			if down[col] > 0 then down[col] = down[col] + 10 end
			nh = nh + 1
			local h = heads[nh]
			if not h then
				h = Look.Text(frame, "GameFontNormal")
				Look.Dress(function() h:SetTextColor(unpack(Look.HEAD)) end)
				heads[nh] = h
			end
			h:ClearAllPoints()
			h:SetPoint("TOPLEFT", frame, "TOPLEFT", PAD + 2 + (col - 1) * (COL + GAP), -FROM - down[col] - 2)
			h:SetText(row[1])
			h:Show()
			down[col] = down[col] + HEADING
		else
			nb = nb + 1
			local box = boxes[nb]
			if not box then
				box = Panel.Row(frame, COL - 24, Refresh)
				boxes[nb] = box
			end
			box.row = row
			box:ClearAllPoints()
			box:SetPoint("TOPLEFT", frame, "TOPLEFT", PAD + (col - 1) * (COL + GAP), -FROM - down[col])
			box:SetChecked(row[2]())
			Look.SetIcon(box.icon, row.icon)
			box.label:SetText(row[1])
			box:Show()
			down[col] = down[col] + ROW
		end
	end
	for i = nh + 1, #heads do heads[i]:Hide() end
	for i = nb + 1, #boxes do boxes[i]:Hide() end
end

-- the corners' step has a map beside them, with the buttons where they'd be
local little = CreateFrame("Frame", nil, frame)
Look.Size(little, COL, 180)
little:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -PAD, -FROM)
Look.Backdrop(little, Look.BOX, { 0.13, 0.12, 0.09, 1 }, { 0.72, 0.5, 0.32, 1 })
local land = little:CreateTexture(nil, "ARTWORK")
land:SetTexture("Interface\\WorldMap\\Elwynn\\Elwynn6")
land:SetPoint("TOPLEFT", little, "TOPLEFT", 2, -2)
land:SetPoint("BOTTOMRIGHT", little, "BOTTOMRIGHT", -2, 2)
land:SetTexCoord(0, 1, 0, 0.68)
land:SetVertexColor(0.75, 0.75, 0.75)
Welcome.little, little.icons = little, {}
for i, look in ipairs({ Look.OPENMAP, Look.Icon("Ability_Hunter_SniperShot"), Look.Icon("INV_Misc_Book_08"), Look.Icon("Ability_Rogue_Sprint") }) do
	local b = Look.EdgeButton(little, 22)
	Look.Size(b.icon, 16)
	Look.SetIcon(b.icon, look)
	b:EnableMouse(false)
	little.icons[i] = b
end
local function FillLittle()
	local corner = ns.Get("railCorner")
	local top = corner:find("top")
	for i, b in ipairs(little.icons) do
		b:ClearAllPoints()
		b:SetPoint(corner:upper(), little, corner:upper(), corner:find("left") and 7 or -7, (top and -1 or 1) * (7 + (i - 1) * 25))
		b:Paint(i == 1 and "on" or nil)
	end
end

--------------------------------------------------------------------------------
-- its foot
--------------------------------------------------------------------------------
local function Go(by)
	at = at + by
	PlaySound("igCharacterInfoTab")
	Welcome.Fill()
end
local function Foot(label, w, run)
	local b = Window.Button(frame, label, run)
	Look.Size(b, w, 24)
	return b
end
local after = Foot(L["Next"], 110, function() if at < #steps then Go(1) else Finish() end end)
after:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -PAD, 20)
local before = Foot(BACK, 90, function() Go(-1) end)
before:SetPoint("RIGHT", after, "LEFT", -8, 0)
local skip = Foot(L["Skip"], 90, Finish)
skip:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", PAD, 20)
Welcome.after, Welcome.before, Welcome.skip = after, before, skip
local count = Look.Text(frame, "GameFontDisable")
count:SetPoint("LEFT", skip, "RIGHT", 12, 0)
local hint = Look.Text(frame, "GameFontDisable", L["The OpenMap button on the map opens the settings, and /openmap welcome brings this back."])
hint:SetPoint("BOTTOMLEFT", skip, "TOPLEFT", 0, 12)
hint:SetWidth(PAGE)

function Welcome.Fill()
	if not frame:IsShown() then return end
	local step = Step()
	local rows, last = step.section(), at == #steps
	title:SetText(step.title)
	text:SetText(step.also and step.also() and step.text .. "\n" .. step.also() or step.text)
	for _, card in ipairs(cards) do card:Hide() end
	if step.id == "style" then
		FillCards(rows)
		rows = {}
	end
	FillRows(rows)
	Look.Show(little, step.id == "buttons")
	if step.id == "buttons" then FillLittle() end
	count:SetText(("%d / %d"):format(at, #steps))
	after:SetText(last and L["Done"] or L["Next"])
	Look.Show(before, at > 1)
	Look.Show(skip, not last)
	Look.Show(hint, last)
	count:ClearAllPoints()
	count:SetPoint("LEFT", last and frame or skip, last and "BOTTOMLEFT" or "RIGHT", last and PAD or 12, last and 32 or 0)
end

-- from its first step
function Welcome.Open()
	steps, at = {}, 1
	for _, step in ipairs(STEPS) do
		if #step.section() > 0 then steps[#steps + 1] = step end
	end
	frame:Show()
	Welcome.Fill()
end

-- once they're in the world, and not in the middle of a fight
local events = CreateFrame("Frame")
local function Start()
	if InCombatLockdown() then return end
	events:UnregisterEvent("PLAYER_ENTERING_WORLD")
	events:UnregisterEvent("PLAYER_REGEN_ENABLED")
	if ns.Kept("welcome").pending then Welcome.Open() end
end
events:RegisterEvent("PLAYER_ENTERING_WORLD")
events:RegisterEvent("PLAYER_REGEN_ENABLED")
events:SetScript("OnEvent", Start)
