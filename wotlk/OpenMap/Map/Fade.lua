-- The map gives way while the player moves, if they've asked for that: faint, as much as they've set, and whole again
-- when they stop. This client draws each picture at a frame's alpha by itself, so those that lie on each other would hide
-- nearly as much as before: each gets its share of what they're to hide together.

local _, ns = ...

local Fade = { at = 1 }                      -- how much of it there is now
ns.Fade = Fade

local Window = ns.Window
local TIME = 0.25                            -- seconds from whole to nothing
local told = {}

-- the alpha of a picture in a frame that's `at`, for it to hide its part of what the stack does (the parts make 1)
function Fade.Share(at, part)
	if at >= 1 then return 1 end
	return (1 - (1 - at) ^ part) / at
end

-- fn(at) whenever it changes, and when the map's drawn anew while it's faint
function Fade.On(fn) told[#told + 1] = fn end

local function Moving()
	if UnitOnTaxi("player") then return false end      -- (nobody's steering)
	return GetUnitSpeed("player") > 0 or GetUnitSpeed("vehicle") > 0
end

local function Want()
	-- (its slider is held: that's what's being chosen)
	if Fade.preview and IsMouseButtonDown("LeftButton") then return ns.Get("movingAlpha") end
	Fade.preview = nil
	return ns.Get("fadeMoving") and Moving() and ns.Get("movingAlpha") or 1
end

local function Tell()
	Window.frame:SetAlpha(Fade.at)
	for _, fn in ipairs(told) do fn(Fade.at) end
end

Window.OnTick(function(dt)
	local want = Want()
	if want == Fade.at then return end
	local step = dt / TIME
	local whole = Fade.at == 1
	Fade.at = want < Fade.at and math.max(want, Fade.at - step) or math.min(want, Fade.at + step)
	Tell()
	if whole ~= (Fade.at == 1) then Window.Redraw() end      -- (a faint one is drawn with its gaps filled)
end)
Window.OnOpened(function()
	Fade.at = Want()
	Tell()
end)
Window.OnDraw(function() if Fade.at < 1 then Tell() end end)

Fade.On(function(at)
	ns.Layers.Thin(at, Window.view)
	ns.DungeonMap.Thin(at)
	ns.Quests.Thin(at)
end)
-- (what's behind the map: with the map faint it would only darken it)
Fade.On(function(at) Window.Ground(at >= 1) end)
