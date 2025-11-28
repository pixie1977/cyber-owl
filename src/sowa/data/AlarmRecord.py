import json
import string

import datetime as dt


class AlarmRecord(object):
    def __init__(self, hour:int=0, minute:int=0, message:string=''):
        self.hour = hour
        self.minute = minute
        self.message = message
        now = dt.datetime.now()
        self.target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

    def toJSON(self):
        return json.dumps(
            self,
            default=lambda o: o.__dict__,
            sort_keys=True,
            indent=4)