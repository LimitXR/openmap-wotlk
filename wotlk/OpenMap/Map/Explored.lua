-- What the character has explored: the pieces of each zone's map the client lists for it, by their size and
-- place ("w:h:x:y"). It only lists the selected map's, so they're gone through once a session and kept.

local _, ns = ...

local Explored = {}
ns.Explored = Explored

local WAIT = 0.5             -- seconds after something was found until the zone is read again
local listeners = {}
local started, due = false, nil

function Explored.Has(zone, key)
	local z = ns.char.explored[zone]
	return z ~= nil and z[key] == true
end

function Explored.Any(zone)
	local z = ns.char.explored[zone]
	return z ~= nil and next(z) ~= nil
end

-- whether there's nothing left of it to find
function Explored.All(zone)
	for key in pairs(ns.Fog[zone] or {}) do
		if key ~= "border" and not Explored.Has(zone, key) then return false end
	end
	return true
end

-- fn(zone) after more of a zone has been explored
function Explored.OnChange(fn) listeners[#listeners + 1] = fn end

-- reads the selected map's pieces
local function Read(zone)
	if not ns.Fog[zone] then return end
	local known, new = ns.char.explored[zone] or {}, false
	for i = 1, GetNumMapOverlays() do
		local texture, w, h, x, y = GetMapOverlayInfo(i)
		if texture and texture ~= "" then
			local key = ("%d:%d:%d:%d"):format(w, h, x, y)
			if not known[key] then known[key], new = true, true end
		end
	end
	if not new then return end
	ns.char.explored[zone] = known
	for _, fn in ipairs(listeners) do fn(zone) end
end

function Explored.Refresh(zone)
	return ns.Position.On(zone, function() Read(zone) end)
end

-- goes through every zone, once a session
function Explored.Start()
	if started then return end
	started = true
	ns.Position.Scan(Read, nil, Explored.All)
end

local frame = CreateFrame("Frame")
frame:Hide()
for _, event in ipairs({ "UI_INFO_MESSAGE", "ZONE_CHANGED", "ZONE_CHANGED_INDOORS", "ZONE_CHANGED_NEW_AREA" }) do
	frame:RegisterEvent(event)
end
-- (that message is also each step of a quest's: only what the client says of a place found is for us)
local FOUND = {}
for _, text in ipairs({ ERR_ZONE_EXPLORED or "", ERR_ZONE_EXPLORED_XP or "" }) do
	if text ~= "" then
		FOUND[#FOUND + 1] = "^" .. text:gsub("%%%d?%$?[sd]", "\001"):gsub("[%^%$%(%)%%%.%[%]%*%+%-%?]", "%%%0"):gsub("\001", ".-") .. "$"
	end
end
local function Found(text)
	for _, pattern in ipairs(FOUND) do if (text or ""):find(pattern) then return true end end
	return #FOUND == 0
end

frame:SetScript("OnEvent", function(self, event, text)
	if event == "UI_INFO_MESSAGE" and not Found(text) then return end
	if not due then due = WAIT end
	self:Show()
end)
frame:SetScript("OnUpdate", function(self, dt)
	due = due - dt
	if due > 0 then return end
	local zone = ns.Position.Home()
	if zone and ns.Fog[zone] and not Explored.All(zone) and not Explored.Refresh(zone) then
		due = WAIT               -- (Blizzard's map is open on another zone: later)
		return
	end
	due = nil
	self:Hide()
end)
