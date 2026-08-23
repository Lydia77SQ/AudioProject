import logging

import httpx

from config import settings

logger = logging.getLogger(__name__)

AMAP_BASE_URL = "https://restapi.amap.com"
AMAP_SUCCESS_STATUS = "1"
SEARCH_RADIUS = 2000
SEARCH_LIMIT = 3


class AmapError(Exception):
    """高德地图业务错误，user_message 为面向用户的友好中文提示。"""

    def __init__(self, user_message: str, log_message: str | None = None):
        self.user_message = user_message
        self.log_message = log_message or user_message
        super().__init__(self.log_message)


async def _amap_get(path: str, params: dict) -> dict:
    if not settings.AMAP_API_KEY:
        raise AmapError(
            "地图服务暂不可用，请稍后再试",
            "高德接口调用失败：未在 backend/.env 中配置 AMAP_API_KEY",
        )

    request_params = {**params, "key": settings.AMAP_API_KEY}

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
            response = await client.get(f"{AMAP_BASE_URL}{path}", params=request_params)
    except httpx.TimeoutException:
        logger.error("高德接口网络请求超时：path=%s，params=%s", path, params)
        raise AmapError(
            "地图服务响应超时，请稍后再试",
            f"高德接口网络请求超时：path={path}",
        )
    except httpx.HTTPError as exc:
        logger.error("高德接口网络请求失败：path=%s，错误=%s", path, exc)
        raise AmapError(
            "地图服务连接失败，请稍后再试",
            f"高德接口网络请求失败：path={path}，错误={exc}",
        )

    try:
        data = response.json()
    except ValueError:
        logger.error(
            "高德接口返回非 JSON：path=%s，HTTP %s",
            path,
            response.status_code,
        )
        raise AmapError(
            "地图服务暂时不可用，请稍后再试",
            f"高德接口返回非 JSON：path={path}，HTTP {response.status_code}",
        )

    return data


def _check_amap_status(data: dict, api_name: str, context: str) -> None:
    status = str(data.get("status", ""))
    if status != AMAP_SUCCESS_STATUS:
        info = data.get("info", "")
        logger.error(
            "高德%s接口调用失败：status=%s，info=%s，%s",
            api_name,
            status,
            info,
            context,
        )
        raise AmapError(
            "地图服务暂时不可用，请稍后再试",
            f"高德{api_name}接口调用失败：status={status}，info={info}，{context}",
        )


def _parse_location(location: str) -> tuple[float, float]:
    parts = location.split(",")
    if len(parts) != 2:
        raise ValueError(f"无效坐标格式：{location}")
    return float(parts[0]), float(parts[1])


async def _geocode_address(address: str, label: str, field_name: str) -> tuple[float, float]:
    data = await _amap_get(
        "/v3/geocode/geo",
        {"address": address},
    )
    _check_amap_status(
        data,
        "地理编码",
        f"{label}（{field_name}）地址={address}",
    )

    count = int(data.get("count", 0) or 0)
    geocodes = data.get("geocodes") or []

    if count == 0 or not geocodes:
        logger.error(
            "高德地理编码未查到结果：%s（%s）地址=%s，count=%s",
            label,
            field_name,
            address,
            count,
        )
        if field_name == "address_a":
            raise AmapError(
                "没识别出你的位置，换个说法再说说",
                f"高德地理编码 count=0：{label}（address_a）地址={address}",
            )
        raise AmapError(
            "没识别出朋友的位置，换个说法再说说",
            f"高德地理编码 count=0：{label}（address_b）地址={address}",
        )

    location = geocodes[0].get("location", "")
    if not location:
        logger.error(
            "高德地理编码结果缺少坐标：%s（%s）地址=%s，geocodes=%s",
            label,
            field_name,
            address,
            geocodes,
        )
        if field_name == "address_a":
            raise AmapError(
                "没识别出你的位置，换个说法再说说",
                f"高德地理编码缺少坐标：address_a 地址={address}",
            )
        raise AmapError(
            "没识别出朋友的位置，换个说法再说说",
            f"高德地理编码缺少坐标：address_b 地址={address}",
        )

    try:
        return _parse_location(location)
    except ValueError as exc:
        logger.error(
            "高德地理编码坐标解析失败：%s（%s）地址=%s，location=%s",
            label,
            field_name,
            address,
            location,
        )
        raise AmapError(
            "有一个地址没识别出来，换个说法再说说",
            f"高德地理编码坐标解析失败：{field_name} 地址={address}，{exc}",
        )


async def _search_nearby_pois(
    lng: float,
    lat: float,
    category: str,
) -> list[dict[str, str]]:
    data = await _amap_get(
        "/v3/place/around",
        {
            "location": f"{lng},{lat}",
            "keywords": category,
            "radius": SEARCH_RADIUS,
            "offset": SEARCH_LIMIT,
            "page": 1,
            "sortrule": "distance",
            "extensions": "base",
        },
    )
    _check_amap_status(
        data,
        "周边搜索",
        f"中点坐标={lng},{lat}，关键词={category}",
    )

    pois = data.get("pois") or []
    if not pois:
        logger.error(
            "高德周边搜索无结果：中点坐标 lng=%s，lat=%s，关键词 category=%s",
            lng,
            lat,
            category,
        )
        raise AmapError(
            "这附近没找到合适的地点，可以试试换个说法",
            f"高德周边搜索 POI 列表为空：lng={lng}，lat={lat}，category={category}",
        )

    places: list[dict[str, str]] = []
    for poi in pois[:SEARCH_LIMIT]:
        name = (poi.get("name") or "").strip()
        address = (poi.get("address") or "").strip()
        if name:
            places.append({"name": name, "address": address})

    if not places:
        logger.error(
            "高德周边搜索无有效 POI：中点坐标 lng=%s，lat=%s，关键词 category=%s，raw_pois=%s",
            lng,
            lat,
            category,
            pois,
        )
        raise AmapError(
            "这附近没找到合适的地点，可以试试换个说法",
            f"高德周边搜索无有效 POI：lng={lng}，lat={lat}，category={category}",
        )

    return places


async def search_meetup_places(
    address_a: str,
    address_b: str,
    category: str,
) -> dict:
    lng_a, lat_a = await _geocode_address(address_a, "我的地址", "address_a")
    lng_b, lat_b = await _geocode_address(address_b, "朋友地址", "address_b")

    mid_lng = (lng_a + lng_b) / 2
    mid_lat = (lat_a + lat_b) / 2

    places = await _search_nearby_pois(mid_lng, mid_lat, category)

    return {
        "midpoint": {"lng": mid_lng, "lat": mid_lat},
        "places": places,
    }
