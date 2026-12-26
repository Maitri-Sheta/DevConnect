from rest_framework.throttling import UserRateThrottle


class RoomRateThrottle(UserRateThrottle):
    scope = 'room_custom'