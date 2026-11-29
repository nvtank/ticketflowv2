variable "RELEASE_TAG" {
  default = "ci"
}

variable "VCS_REF" {
  default = "unknown"
}

group "default" {
  targets = ["api", "web", "migrate"]
}

target "common" {
  context    = "."
  dockerfile = "infrastructure/Dockerfile"
  args       = { VCS_REF = VCS_REF }
  output     = ["type=docker"]
}

target "api" {
  inherits   = ["common"]
  target     = "api"
  tags       = ["tixflow-v2-api:${RELEASE_TAG}"]
  cache-from = ["type=gha,scope=ci-staging-api"]
  cache-to   = ["type=gha,scope=ci-staging-api,mode=max"]
}

target "web" {
  inherits   = ["common"]
  target     = "web"
  tags       = ["tixflow-v2-web:${RELEASE_TAG}"]
  cache-from = ["type=gha,scope=ci-staging-web"]
  cache-to   = ["type=gha,scope=ci-staging-web,mode=max"]
}

target "migrate" {
  inherits   = ["common"]
  target     = "migrate"
  tags       = ["tixflow-v2-migrate:${RELEASE_TAG}"]
  cache-from = ["type=gha,scope=ci-staging-migrate"]
  cache-to   = ["type=gha,scope=ci-staging-migrate,mode=max"]
}
