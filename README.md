# 조명에 대한 기록

사진 폴더를 기반으로 GitHub Pages에 자동 배포하는 사이트입니다.

- `사진/day/8.jpg`, `사진/night/8.jpg`처럼 같은 파일명으로 낮과 밤 사진을 추가합니다.
- 위치 정보가 없으면 `사진/locations.json`에 `"8": {"lat": 위도, "lng": 경도}`를 추가합니다.
- `main`에 커밋하면 Actions에서 사진 목록 생성과 배포가 자동 실행됩니다.
- 사진 안의 GPS보다 `locations.json`의 좌표를 우선 사용합니다.
- 위치를 지정하지 않은 사진은 지도에 표시되지 않습니다.

Pages 설정의 Source는 **GitHub Actions**를 사용합니다.
공개 사이트에는 별도의 실행 서버나 Supabase가 필요하지 않습니다.

로컬 빌드: `python3 -m pip install -r requirements.txt` 후 `python3 build_site.py`.
배포 파일은 `dist/`에 생성됩니다. `server.py`는 빌드 시 GPS를 읽는 데 사용됩니다.
