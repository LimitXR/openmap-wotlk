-- The text players read: ns.L["English"] is it in the client's language, or as it is where there's none.

local _, ns = ...

ns.L = setmetatable({}, { __index = function(_, text) return text end })

function ns.Say(text) DEFAULT_CHAT_FRAME:AddMessage("|cffe6b85cOpenMap|r: " .. text) end
