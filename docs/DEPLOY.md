# 발표용 화면 배포 (Streamlit Community Cloud)

발표(12/21)에서 쓸 화면을 무료로 인터넷에 띄우는 방법. 화면(`app.py`)만 올린다. 금융기관용 API(`api/`)는 이번 배포 대상이 아니다.

## 왜 Streamlit Community Cloud인가
- 무료이고, GitHub 저장소와 진입 파일(`app.py`)만 고르면 몇 분 안에 뜬다. 서버 설정 파일을 따로 쓸 필요가 없다.
- 저장소가 공개 저장소라 기본 GitHub 권한만으로 연결된다.
- `requirements.txt`를 그대로 설치하고, 파이썬 기본값이 3.12라 CI(`.github/workflows`)와 같다.
- 자원 한도(메모리 최대 약 2.7GB)는 결과 파일 4개(약 2.5MB)를 읽는 데 충분하다.

## 결과 파일을 어디서 읽나
배포 서버에는 `data/processed/`가 없다(.gitignore). 그래서 서울판 결과 사본을 저장소 루트 `published/seoul/`에 올리고,
`core/config.py`의 `resolve_published_dir()`이 아래 순서로 폴더를 고른다. 배포 서버에서는 별도 설정 없이 3번으로 간다.

1. 환경 변수 `PUBLISHED_DIR`가 있으면 그 값(상대 경로는 저장소 루트 기준)
2. 로컬에서 `make_all`로 만든 `data/processed/published/`가 있으면 그것
3. 저장소의 `published/`
4. 아무것도 없으면 가상 데이터로 띄우고 화면 맨 위에 경고 → **배포 화면에 가상 데이터 경고가 보이면 `published/seoul/`이 저장소에 안 올라간 것**

결과를 새로 만들었으면 `python -m experiments.make_all --only seoul` 뒤에
`data/processed/published/seoul/`의 4개 파일(`history.csv`, `meta.json`, `scorecard.csv`, `scores.csv`)을 `published/seoul/`에 복사해 커밋한다.
`main`에 병합되면 배포 화면이 자동으로 다시 뜬다.

## 처음 배포하는 순서 (사람이 할 일, 10분)
배포하는 사람은 저장소 **관리자(admin) 권한**이 있어야 한다. 이 저장소는 개인 계정(kimjunseok00) 소유라 협업자에게 Admin을 줄 수 없고(개인 저장소는 소유자·협업자 두 단계뿐), **소유자인 준석이 직접 배포**한다.
팀원이 배포해야 한다면 저장소를 GitHub 조직(Organization)으로 옮긴 뒤 그 팀원에게 Admin 역할을 준다.

1. `published/seoul/` 4개 파일이 `main`에 올라가 있는지 확인한다.
2. https://share.streamlit.io 에 GitHub 계정으로 로그인한다(처음이면 GitHub 연결 허용).
3. 오른쪽 위 **Create app** → **Yup, I have an app**.
4. 입력: Repository `kimjunseok00/sangkwon-yebo`, Branch `main`, Main file path `app.py`.
5. App URL에 알아보기 쉬운 주소를 적는다(예: `sangkwon-yebo`). 이미 쓰이고 있으면 다른 이름으로.
6. **Advanced settings**: Python version은 `3.12` 그대로 둔다. Secrets는 비워 둬도 된다
   (설명 문장은 기본값 `USE_MOCK=1`의 문장 틀로 나온다). Gemini 설명을 쓰려면 아래처럼 적는다. 키는 저장소에 쓰지 않는다.
   ```toml
   USE_MOCK = "0"
   GEMINI_API_KEY = "발급받은 키"
   ```
7. **Deploy** → 설치 로그가 끝날 때까지 몇 분 기다린다.
8. 확인할 것: 화면 맨 위에 **가상 데이터 경고가 없어야** 하고, 옆 칸에 "서울판 (상권 단위)"와 결과 만든 날이 보여야 한다.
   성적표 숫자가 발표 자료(상위 10% 정밀도 49.2%, 주의 적중률 39.9%)와 같은지 본다.
9. 주소를 팀 대화방과 발표 자료에 붙인다.

## 발표 당일 주의
- 12시간 동안 아무도 안 들어오면 앱이 잠든다. 발표 **30분 전**에 한 번 열어서 깨워 둔다
  (잠든 화면에서 "Yes, get this app back up!"을 누르면 누구나 깨울 수 있다).
- 인터넷이 안 될 때를 대비해 로컬에서도 띄울 수 있게 해 둔다: `streamlit run app.py`.

## 문제가 생기면
- 설치 실패: Community Cloud 화면 오른쪽 아래 **Manage app**에서 로그를 본다. 대개 `requirements.txt`의 버전 문제다.
- 가상 데이터 경고가 뜸: `published/seoul/meta.json`이 `main`에 있는지 확인한다.
- 지도 배경이 안 나옴: 지도 타일은 외부 서버에서 받으므로 발표장 인터넷 차단 여부를 확인한다.

참고: [Deploy your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy),
[Secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management),
[Manage your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)
