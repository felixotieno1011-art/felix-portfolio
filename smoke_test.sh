#!/usr/bin/env bash
# Usage: ./smoke_test.sh https://your-site.vercel.app [/your-admin-path]
BASE="${1%/}"; ADMIN="$2"
[ -z "$BASE" ] && { echo "Usage: $0 https://site [/admin-path]"; exit 1; }
pass=0; fail=0

check() {  # name, expected, actual
  if [ "$2" = "$3" ]; then echo "PASS  $1"; pass=$((pass+1))
  else echo "FAIL  $1  (expected $2, got $3)"; fail=$((fail+1)); fi
}
has() {    # name, needle, haystack
  if echo "$3" | grep -qi -- "$2"; then echo "PASS  $1"; pass=$((pass+1))
  else echo "FAIL  $1  (missing: $2)"; fail=$((fail+1)); fi
}
code() { curl -s -o /dev/null -w "%{http_code}" "$@"; }

echo "== Pages & static files"
check "home page"            200 "$(code $BASE/)"
check "post page"            200 "$(code $BASE/post.html)"
check "css"                  200 "$(code $BASE/css/style.css)"
check "js"                   200 "$(code $BASE/js/main.js)"
check "CV pdf"               200 "$(code $BASE/Felix_Otieno_Technology_CV.pdf)"
has   "fonts import fixed"   "fonts.googleapis.com" "$(curl -s $BASE/css/style.css | head -3)"

echo "== API"
check "health"               200 "$(code $BASE/api/health)"
has   "projects is JSON"     "^\[" "$(curl -s $BASE/api/projects)"
has   "posts is JSON"        "^\[" "$(curl -s $BASE/api/posts)"
has   "profile has skills"   "skills" "$(curl -s $BASE/api/profile)"
has   "rss is XML"           "<rss" "$(curl -s $BASE/rss.xml)"
check "bad post id"          400 "$(code $BASE/api/posts/abc)"
check "missing post"         404 "$(code $BASE/api/posts/999999)"

echo "== Auth & hiding"
check "/admin hidden"        404 "$(code $BASE/admin)"
check "admin.html hidden"    404 "$(code $BASE/admin.html)"
check "admin API needs auth" 401 "$(code $BASE/api/admin/projects)"
check "bad token rejected"   401 "$(code -H 'Authorization: Bearer nope' $BASE/api/admin/me)"
check "bad login (counts 1 failed attempt)" 401 \
  "$(code -X POST $BASE/api/admin/login -d '{"username":"x","password":"y"}')"
t="$(code --path-as-is $BASE/../backend/app/main.py)"
if [ "$t" = 400 ] || [ "$t" = 404 ]; then echo "PASS  path traversal blocked ($t)"; pass=$((pass+1)); else echo "FAIL  path traversal blocked ($t)"; fail=$((fail+1)); fi
check "private/ not exposed"   404 "$(code $BASE/private/admin.html)"
check "backend/ not exposed"   404 "$(code $BASE/backend/app/main.py)"
[ -n "$ADMIN" ] && check "secret admin path serves" 200 "$(code $BASE$ADMIN)"

echo "== Contact form validation"
check "empty contact rejected" 400 "$(code -X POST $BASE/api/contact -d '{}')"
check "bad email rejected"     400 \
  "$(code -X POST $BASE/api/contact -d '{"name":"a","email":"nope","message":"long enough message"}')"

echo "== Headers"
H="$(curl -sI $BASE/)"
has "nosniff"        "x-content-type-options: nosniff" "$H"
has "frame deny"     "x-frame-options: DENY" "$H"
has "CSP"            "content-security-policy" "$H"
has "HSTS"           "strict-transport-security" "$H"
check "HEAD works"   200 "$(code -I $BASE/)"

echo; echo "Passed: $pass   Failed: $fail"
[ $fail -eq 0 ]
