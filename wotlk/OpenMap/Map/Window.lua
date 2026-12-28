-- The window: its frame and buttons, the wheel to zoom and dragging to move the map.

local _, ns = ...
local L = ns.L

local Window = {}
ns.Window = Window

local WIDTH, HEIGHT = 1000, 700
local MIN_WIDTH, MIN_HEIGHT = 700, 400
local EDGE, BAR, FOOT = 8, 28, 22
local WHEEL = 1.25
local OPEN_SCALE = 12
local CLOSEST, CLOSEST_PAINTED = 48, 32      -- the closest scale with the terrain, and without

local dirty, placed, full = false, false, false
local hosted                                 -- what it covers inside another window (Trial.lua)
local drags                                  -- the cursor's last place while the map is dragged
local drawn, ticks, closed = {}, {}, {}

local frame = CreateFrame("Frame", "OpenMapFrame", UIParent)
frame:Hide()
frame:SetWidth(WIDTH)
frame:SetHeight(HEIGHT)
frame:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
frame:SetFrameStrata("HIGH")
frame:SetToplevel(true)
frame:SetMovable(true)
frame:SetResizable(true)
frame:SetMinResize(MIN_WIDTH, MIN_HEIGHT)
frame:SetClampedToScreen(true)
frame:EnableMouse(true)
frame:SetBackdrop({ bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background",
	edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 16,
	insets = { left = 4, right = 4, top = 4, bottom = 4 } })
tinsert(UISpecialFrames, "OpenMapFrame")     -- Escape closes it

local bar = CreateFrame("Frame", nil, frame)
bar:SetPoint("TOPLEFT", frame, "TOPLEFT", EDGE, -4)
bar:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -EDGE, -4)
bar:SetHeight(BAR)
bar:EnableMouse(true)
bar:RegisterForDrag("LeftButton")

local title = bar:CreateFontString(nil, "OVERLAY", "GameFontNormal")
title:SetPoint("LEFT", bar, "LEFT", 4, 0)
title:SetText("OpenMap")

local close = CreateFrame("Button", nil, bar, "UIPanelCloseButton")
close:SetPoint("RIGHT", bar, "RIGHT", 6, 0)
close:SetScript("OnClick", function() frame:Hide() end)

-- a plain button as wide as its text
function Window.Button(parent, text, onClick)
	local b = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
	b:SetHeight(20)
	b:SetScript("OnClick", onClick)
	function b:Label(label)
		self:SetText(label)
		self:SetWidth(self:GetTextWidth() + 24)
	end
	b:Label(text)
	return b
end

local fullButton = Window.Button(bar, L["Full screen"], function() Window.SetFull(not full) end)
fullButton:SetPoint("RIGHT", close, "LEFT", 0, 0)
local blizzard = Window.Button(bar, L["Blizzard map"], function() ns.Open.Blizzard() end)
blizzard:SetPoint("RIGHT", fullButton, "LEFT", -4, 0)

local foot = CreateFrame("Frame", nil, frame)
foot:SetPoint("BOTTOMLEFT", frame, "BOTTOMLEFT", EDGE, 5)
foot:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -EDGE, 5)
foot:SetHeight(FOOT)

-- a scroll frame is what clips on this client: the map hangs from its child
local area = CreateFrame("ScrollFrame", nil, frame)
area:SetPoint("TOPLEFT", frame, "TOPLEFT", EDGE, -BAR - EDGE)
area:EnableMouse(true)
area:EnableMouseWheel(true)
local canvas = CreateFrame("Frame", nil, area)
area:SetScrollChild(canvas)

local view = ns.View.New(WIDTH, HEIGHT, { 0, 0, ns.Geometry.WIDTH, ns.Geometry.HEIGHT })
Window.view, Window.canvas, Window.area, Window.frame, Window.bar, Window.foot = view, canvas, area, frame, bar, foot
ns.Layers.Create(canvas)

local grip = CreateFrame("Button", nil, frame)
grip:SetWidth(16)
grip:SetHeight(16)
grip:SetPoint("BOTTOMRIGHT", frame, "BOTTOMRIGHT", -4, 4)
grip:SetNormalTexture("Interface\\ChatFrame\\UI-ChatIM-SizeGrabber-Up")

--------------------------------------------------------------------------------
-- its place and size, kept for each character
--------------------------------------------------------------------------------
local function Fit()
	local w, h = frame:GetWidth() - 2 * EDGE, frame:GetHeight() - BAR - FOOT - 2 * EDGE
	area:SetWidth(w)
	area:SetHeight(h)
	canvas:SetWidth(w)
	canvas:SetHeight(h)
	view:Resize(w, h)
	dirty = true
end

local function Apply()
	if hosted then return end
	local scale = ns.Get("scale")
	frame:SetScale(scale)
	local w, h = UIParent:GetWidth() / scale, UIParent:GetHeight() / scale
	frame:ClearAllPoints()
	if full then
		frame:SetWidth(w)
		frame:SetHeight(h)
		frame:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 0, 0)
		grip:Hide()
	else
		local p = type(ns.char.window) == "table" and ns.char.window or {}
		local fw = math.min(w, ns.IsNumber(p.w, MIN_WIDTH, 1e4) and p.w or WIDTH)
		local fh = math.min(h, ns.IsNumber(p.h, MIN_HEIGHT, 1e4) and p.h or HEIGHT)
		frame:SetWidth(fw)
		frame:SetHeight(fh)
		-- (kept on the screen, whatever its size was then)
		local x = math.max(0, math.min(w - fw, ns.IsNumber(p.x, -1e4, 1e4) and p.x or (w - fw) / 2))
		local y = math.max(0, math.min(h - fh, ns.IsNumber(p.y, -1e4, 1e4) and p.y or (h - fh) / 2))
		frame:SetPoint("TOPLEFT", UIParent, "TOPLEFT", x, -y)
		grip:Show()
	end
	fullButton:Label(full and L["Window"] or L["Full screen"])
	Fit()
	placed = true
end

local function Keep()
	frame:StopMovingOrSizing()
	frame:SetUserPlaced(false)               -- (the client would keep its own idea of its place)
	if hosted or full or not placed or not frame:GetLeft() then return end
	ns.char.window = { x = frame:GetLeft(), y = UIParent:GetHeight() / frame:GetScale() - frame:GetTop(),
		w = frame:GetWidth(), h = frame:GetHeight() }
end

function Window.SetFull(on)
	if hosted then return end
	full = on and true or false
	ns.char.full = full
	Apply()
end

function Window.IsFull() return full end

-- over the other window's map, whatever size that has now
function Window.Refit()
	if not hosted then return end
	frame:SetScale(1)
	local k = hosted:GetEffectiveScale() / frame:GetEffectiveScale()
	frame:SetWidth(hosted:GetWidth() * k)
	frame:SetHeight(hosted:GetHeight() * k)
	Fit()
	frame:Show()
end

-- puts the window in another one, over that part of it; nil: back on its own
function Window.Host(parent, over)
	frame:Hide()
	hosted = over
	frame:SetParent(parent or UIParent)
	frame:ClearAllPoints()
	-- (Escape's windows are closed as Blizzard's map opens: it can't be one of them in there)
	for i = #UISpecialFrames, 1, -1 do
		if UISpecialFrames[i] == "OpenMapFrame" then table.remove(UISpecialFrames, i) end
	end
	for _, button in ipairs({ close, fullButton, blizzard, grip }) do
		if hosted then button:Hide() else button:Show() end
	end
	if hosted then
		frame:SetFrameStrata(parent:GetFrameStrata())
		frame:SetFrameLevel(over:GetFrameLevel() + 20)
		frame:SetPoint("TOPLEFT", over, "TOPLEFT", 0, 0)
		placed = true
		Window.Refit()
		Window.CenterOn(ns.Geometry.WIDTH / 2, ns.Geometry.HEIGHT / 2, 0)
	else
		tinsert(UISpecialFrames, "OpenMapFrame")
		frame:SetFrameStrata("HIGH")
		placed = false                       -- (it takes its own place again when it's next opened)
	end
end

bar:SetScript("OnDragStart", function() if not full and not hosted then frame:StartMoving() end end)
bar:SetScript("OnDragStop", Keep)
grip:SetScript("OnMouseDown", function() if not full then frame:StartSizing("BOTTOMRIGHT") end end)
grip:SetScript("OnMouseUp", Keep)
frame:SetScript("OnSizeChanged", function() if placed then Fit() end end)

local events = CreateFrame("Frame")
events:RegisterEvent("DISPLAY_SIZE_CHANGED")
events:RegisterEvent("UI_SCALE_CHANGED")
events:SetScript("OnEvent", function() if placed then Apply() end end)

--------------------------------------------------------------------------------
-- the mouse
--------------------------------------------------------------------------------
-- the cursor, in px from the map's top left corner
function Window.Cursor()
	local x, y = GetCursorPosition()
	local s = area:GetEffectiveScale()
	return x / s - area:GetLeft(), area:GetTop() - y / s
end

-- where it is on the map, or nil outside it
function Window.CursorOnMap()
	local px, py = Window.Cursor()
	if px < 0 or py < 0 or px > view.w or py > view.h then return nil end
	return view:ToWorld(px, py)
end

area:SetScript("OnMouseWheel", function(_, delta)
	local px, py = Window.Cursor()
	view:ZoomAt(delta > 0 and WHEEL or 1 / WHEEL, px, py)
end)
area:SetScript("OnMouseDown", function(_, button)
	if button == "LeftButton" then drags = { Window.Cursor() } end
end)
area:SetScript("OnMouseUp", function(_, button)
	if button == "LeftButton" then drags = nil end
end)

--------------------------------------------------------------------------------
-- drawing
--------------------------------------------------------------------------------
-- fn() after the map has been drawn anew
function Window.OnDraw(fn) drawn[#drawn + 1] = fn end
-- fn(seconds) every frame it's open
function Window.OnTick(fn) ticks[#ticks + 1] = fn end
function Window.OnClosed(fn) closed[#closed + 1] = fn end
function Window.Redraw() dirty = true end

frame:SetScript("OnUpdate", function(_, dt)
	-- (let go outside the window, the map isn't told)
	if drags and not IsMouseButtonDown("LeftButton") then drags = nil end
	if drags then
		local px, py = Window.Cursor()
		if px ~= drags[1] or py ~= drags[2] then
			view:Pan(px - drags[1], py - drags[2])
			drags[1], drags[2] = px, py
			dirty = true
		end
	end
	if view:Step(dt) then dirty = true end
	if dirty then
		dirty = ns.Layers.Draw(view)
		for _, fn in ipairs(drawn) do fn() end
	end
	for _, fn in ipairs(ticks) do fn(dt) end
end)

frame:SetScript("OnHide", function()
	drags = nil
	Keep()
	if placed and not hosted then ns.char.last = { x = view.x, y = view.y, scale = view.target } end
	for _, fn in ipairs(closed) do fn() end
end)

function Window.CenterOn(x, y, scale)
	view:CenterOn(x, y, scale or view.target)
	dirty = true
end

-- the whole of a rectangle of the map, with some room round it
function Window.ShowRect(x0, y0, x1, y1)
	Window.CenterOn((x0 + x1) / 2, (y0 + y1) / 2, math.min(view.w / (x1 - x0), view.h / (y1 - y0), 24) * 0.9)
end

local function Last()
	local last = ns.char.last
	if type(last) == "table" and ns.IsNumber(last.x, 0, ns.Geometry.WIDTH) and ns.IsNumber(last.y, 0, ns.Geometry.HEIGHT)
		and ns.IsNumber(last.scale, 0, 1e3) then
		return last.x, last.y, last.scale
	end
end

function Window.Open()
	if not placed then
		full = ns.char.full == true
		Apply()
	end
	local x, y, scale
	if ns.Get("openAt") == "player" then
		x, y = ns.Position.Player(true)
		scale = OPEN_SCALE
	end
	if not x then x, y, scale = Last() end
	if x then
		Window.CenterOn(x, y, scale)
	else
		Window.CenterOn(ns.Geometry.WIDTH / 2, ns.Geometry.HEIGHT / 2, 0)      -- (all of it)
	end
	frame:Show()
	ns.Explored.Start()
end

function Window.Close() frame:Hide() end
function Window.IsOpen() return frame:IsShown() end

local function Limit()
	view.max = ns.Get("terrain") and CLOSEST or CLOSEST_PAINTED
	view:Resize(view.w, view.h)
	dirty = true
end
ns.OnLoaded(Limit)
ns.OnSetting("terrain", Limit)
ns.OnSetting("unexplored", Window.Redraw)
ns.OnSetting("scale", function() if placed then Apply() end end)
ns.Explored.OnChange(Window.Redraw)
