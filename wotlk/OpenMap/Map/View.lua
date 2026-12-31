-- What part of the map is on screen: its centre (map units) and scale (screen px per map unit).
-- Screen px run from the view's top left corner, y down. Touches no game API.

local _, ns = ...

local View = {}
View.__index = View
ns.View = View

local SPEED = 12         -- how fast a zoom closes in on its target (per second)

-- bounds = { x0, y0, x1, y1 }: the map can't be moved past them. view.max is the closest scale
-- (32: two screen px per px of a baked tile), view.times the closest in times the whole of them
function View.New(w, h, bounds)
	local view = setmetatable({ w = w, h = h, px = w / 2, py = h / 2, bounds = bounds, max = 32, whole = { bounds[3] - bounds[1], bounds[4] - bounds[2] } }, View)
	view:CenterOn((bounds[1] + bounds[3]) / 2, (bounds[2] + bounds[4]) / 2, 1)
	return view
end

-- the scale at which the whole of the bounds fits
function View:MinScale()
	local b = self.bounds
	return math.min(self.w / (b[3] - b[1]), self.h / (b[4] - b[2]))
end

-- the scale the whole of the first bounds, Azeroth's, fits at: what the zoom's steps are told in, in any world
function View:Whole() return math.min(self.w / self.whole[1], self.h / self.whole[2]) end

-- how many times closer than that it is
function View:Times(scale) return (scale or self.scale) / self:Whole() end

function View:ClampScale(scale)
	return math.max(self:MinScale(), math.min(self.max, self:Whole() * (self.times or 1e9), scale))
end

-- to another world: all of it in view
function View:Enter(bounds)
	self.bounds = bounds
	self:CenterOn((bounds[1] + bounds[3]) / 2, (bounds[2] + bounds[4]) / 2, 0)
end

-- one axis: the view's centre kept inside, or in the middle where the view is the wider
local function Inside(c, half, lo, hi)
	if half * 2 >= hi - lo then return (lo + hi) / 2 end
	return math.max(lo + half, math.min(hi - half, c))
end

function View:Clamp()
	local b = self.bounds
	self.x = Inside(self.x, self.w / 2 / self.scale, b[1], b[3])
	self.y = Inside(self.y, self.h / 2 / self.scale, b[2], b[4])
end

function View:ToWorld(px, py)
	return self.x + (px - self.w / 2) / self.scale, self.y + (py - self.h / 2) / self.scale
end

function View:ToScreen(x, y)
	return (x - self.x) * self.scale + self.w / 2, (y - self.y) * self.scale + self.h / 2
end

function View:CenterOn(x, y, scale)
	self.x, self.y = x, y
	self.scale = self:ClampScale(scale)
	self.target, self.goal = self.scale, nil
	self:Clamp()
end

-- moves there bit by bit: about the one spot of the window that shows the same place before and after, or
-- straight there where the zoom hardly changes
function View:GlideTo(x, y, scale)
	local b = self.bounds
	scale = self:ClampScale(scale)
	x, y = Inside(x, self.w / 2 / scale, b[1], b[3]), Inside(y, self.h / 2 / scale, b[2], b[4])
	self.target, self.goal = scale, { x, y, straight = math.abs(scale / self.scale - 1) < 0.05 }
	if not self.goal.straight then
		local k = 1 / self.scale - 1 / scale
		self.px, self.py = self.w / 2 + (x - self.x) / k, self.h / 2 + (y - self.y) / k
	end
end

-- starts a zoom that keeps what's under (px, py) there; more of them add up
function View:ZoomAt(factor, px, py)
	self.target = self:ClampScale(self.target * factor)
	self.px, self.py, self.goal = px, py, nil
end

-- moves a zoom on; false once there's nothing left to move
function View:Step(dt)
	local goal = self.goal
	if self.scale == self.target and not goal then return false end
	local left = math.exp(-SPEED * dt)
	local x, y = self:ToWorld(self.px, self.py)
	self.scale = self.target * (self.scale / self.target) ^ left
	if math.abs(self.scale / self.target - 1) < 0.001 then self.scale = self.target end
	local near = self.scale == self.target
	if goal and goal.straight then
		self.x, self.y = goal[1] + (self.x - goal[1]) * left, goal[2] + (self.y - goal[2]) * left
		near = near and math.max(math.abs(self.x - goal[1]), math.abs(self.y - goal[2])) * self.scale < 0.5
	else
		self.x = x - (self.px - self.w / 2) / self.scale
		self.y = y - (self.py - self.h / 2) / self.scale
	end
	if goal and near then self.x, self.y, self.goal = goal[1], goal[2], nil end
	self:Clamp()
	return true
end

-- drags the map by screen px; a zoom under way goes on about the same spot of the map
function View:Pan(dx, dy)
	if self.goal then
		if self.goal.straight then self.target = self.scale end
		self.goal = nil
	end
	self.x, self.y = self.x - dx / self.scale, self.y - dy / self.scale
	self.px, self.py = self.px + dx, self.py + dy
	self:Clamp()
end

function View:Resize(w, h)
	self.w, self.h = w, h
	self.scale, self.target = self:ClampScale(self.scale), self:ClampScale(self.target)
	self:Clamp()
end
