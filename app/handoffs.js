db = db.getSiblingDB("repair")
db.calls.find({human:true}, {visit:1, action:1, reason:1, priority:1, day:1, _id:0})
        .sort({day:-1, visit:1})
