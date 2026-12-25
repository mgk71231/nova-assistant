# NOVA

**A Korean voice assistant for Windows, with a glowing particle orb. Say "노바" and it plays YouTube, opens apps, finds files and talks back.**

한국어로 말하면 유튜브를 틀고, 앱을 열고, 파일을 찾아 주는 윈도우용 음성 비서예요.

![NOVA](docs/screenshot.png)

> The interface and voice commands are in Korean only.

## 수정 버전 (v11)

- 유튜브 창 안의 영상을 직접 눌러 틀어요. 영상마다 번호표가 붙어서 "3번째 영상 켜 줘"라고 하면 돼요.
- "화면에 있는 고양이 영상 켜 줘"처럼 제목으로도 골라요.
- "아래로 내려 줘", "광고 넘겨 줘", "30초 앞으로", "1.5배속으로 틀어 줘"도 돼요.
- 노바가 연 유튜브 창에서만 돼요. 평소 쓰는 크롬 창은 건드리지 않아요.

## 할 수 있는 일

| | 이렇게 말해요 |
|---|---|
| 유튜브 | "유튜브 열어 줘", "3번째 영상 켜 줘", "광고 넘겨 줘", "30초 앞으로" |
| 앱과 창 | "메모장 열어 줘", "크롬이랑 메모장 반반으로 해 줘" |
| 파일 | "과제 피피티 찾아 줘", "1번 열어 줘" |
| 예약과 반복 | "30분 뒤에 노래 꺼 줘", "매일 아침 8시에 브리핑 해 줘" |
| 생활 정보 | "내일 날씨 어때", "미세먼지 어때", "100달러 얼마야" |
| 돌려 말하기 (구글 키 필요) | "아까 그거 말고 좀 신나는 걸로 하고 소리는 줄여" |
| 대화 모드 (구글 키 필요) | "대화하자" |

## 시작하기

준비물: 윈도우 10 이상, [Python](https://www.python.org/downloads/) 3.8 이상, 크롬

1. 초록색 **Code** 버튼 > **Download ZIP**을 누르고 압축을 풀어요.
2. `NOVA.bat`을 두 번 눌러요.
3. 크롬이 마이크를 써도 되는지 물으면 **허용**을 눌러요.
4. "노바"라고 부르고 할 일을 말해요. 잘 못 알아들으면 **설정 > 내 발음 익히기**를 눌러요.

기본 기능은 추가 설치 없이 돼요. 아래는 선택이에요.

- **구글 AI 키**: [Google AI Studio](https://aistudio.google.com/apikey)에서 만들어 설정에 넣어요. 무료 한도 안에서 쓸 수 있어요.
- **사람 같은 목소리**: 업그레이드에서 설치해요 (약 450MB, 내 컴퓨터에서 실행).
- **노트북 AI**: [Ollama](https://ollama.com)로 내 컴퓨터에서 대화해요 (약 3.4GB).

## 개인정보

- 마이크가 켜져 있는 동안 소리는 글자로 바꾸기 위해 크롬을 거쳐 구글로 보내져요.
- 구글 키를 쓰면 말한 내용과 할 일, 알림, 기억해 달라고 한 것, 유튜브 제목, 열린 프로그램 이름을 구글 AI로 보내요. 대화 모드에서는 마이크 소리도 보내요.
- 키와 할 일은 내 컴퓨터의 `%LOCALAPPDATA%\NovaAssistant`에만 저장돼요. 키는 암호화하지 않아요.
- 파일 삭제, 메시지 전송, 결제, 컴퓨터 끄기 기능은 일부러 넣지 않았어요.

## 알려진 한계

- 윈도우와 크롬에서만 돼요.
- 예약과 알림은 노바가 켜져 있을 때만 울려요.
- 유튜브 검색은 공식 API가 아니라 검색 페이지를 읽어요. 유튜브가 바뀌면 고쳐야 할 수 있어요.
- AI 답은 틀릴 수 있어요.
- 사람 같은 목소리는 만든 회사(Supertone)가 개발을 끝낸 오픈 모델을 써요. 내려받는 곳이 없어지면 새로 설치하지 못할 수 있어요. 그때는 크롬 기본 음성으로 말해요.

## 만든 방법

Python 기본 라이브러리로 만든 로컬 서버와 WebGL 화면이에요. Claude와 함께 만들었어요.

## 고마운 곳

[Supertonic](https://github.com/supertone-inc/supertonic) (목소리) · [Open-Meteo](https://open-meteo.com) (날씨, 미세먼지, CAMS 자료) · [ExchangeRate-API](https://www.exchangerate-api.com) (환율) · 위키백과 · Google 뉴스

## 라이선스

코드는 [MIT](LICENSE)예요. `voices` 폴더의 `X2.json`과 `X3.json`은 Supertone Inc.의 Supertonic 3 기본 목소리(M4와 M5, M4와 M1)를 섞어 바꾼 파일이라 [따로 정해진 라이선스](voices/LICENSE.txt)를 따라요.
