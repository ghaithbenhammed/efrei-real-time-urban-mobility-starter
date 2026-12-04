
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        skipDefaultCheckout(true)
        timeout(time: 30, unit: 'MINUTES')
    }

    environment {
        SONAR_HOST_URL = 'http://sonarqube:9000'
        DOCKER_NAMESPACE = 'ghaithbhh'
    }

    triggers {
        pollSCM('H/2 * * * *')
    }

    stages {

        stage('Checkout GitHub') {
            steps {
                git branch: 'dev',
                    url: 'https://github.com/ghaithbenhammed/efrei-real-time-urban-mobility-starter.git'

                script {
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short HEAD',
                        returnStdout: true
                    ).trim()
                }

                sh 'git log -1 --oneline'
            }
        }

        stage('Tests and Coverage') {
            steps {
                sh '''
                    docker run --rm -i \
                        -v urban-mobility-ci_jenkins_home:/var/jenkins_home \
                        -w "$WORKSPACE" \
                        python:3.12-slim \
                        sh -c "
                            pip install --no-cache-dir -r requirements.txt &&
                            python -m pytest \
                                --cov=starter \
                                --cov=data_pipeline \
                                --cov=backend \
                                --cov=frontend \
                                --cov-report=term-missing \
                                --cov-report=xml:coverage.xml \
                                --cov-fail-under=80 \
                                --junitxml=test-results.xml
                        "
                '''
            }
        }

        stage('SonarQube and Quality Gate') {
            steps {
                withCredentials([
                    string(
                        credentialsId: 'sonarqube-token',
                        variable: 'SONAR_TOKEN'
                    )
                ]) {
                    sh '''
                        set +x

                        docker run --rm \
                            --network urban-mobility-ci_default \
                            -e SONAR_HOST_URL \
                            -e SONAR_TOKEN \
                            -v urban-mobility-ci_jenkins_home:/var/jenkins_home \
                            -w "$WORKSPACE" \
                            sonarsource/sonar-scanner-cli \
                            -Dsonar.working.directory=/tmp/sonar-work \
                            -Dsonar.qualitygate.wait=true \
                            -Dsonar.qualitygate.timeout=300
                    '''
                }
            }
        }

        stage('Docker Build') {
            steps {
                sh '''
                    docker build \
                        -t "$DOCKER_NAMESPACE/urban-mobility-etl:$IMAGE_TAG" \
                        .

                    docker build \
                        -f backend/Dockerfile \
                        -t "$DOCKER_NAMESPACE/urban-mobility-backend:$IMAGE_TAG" \
                        .

                    docker build \
                        -f frontend/Dockerfile \
                        -t "$DOCKER_NAMESPACE/urban-mobility-frontend:$IMAGE_TAG" \
                        .
                '''
            }
        }

        stage('Docker Hub Publish') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DOCKER_USER',
                        passwordVariable: 'DOCKER_TOKEN'
                    )
                ]) {
                    sh '''
                        set +x

                        export DOCKER_CONFIG="$(mktemp -d)"
                        trap 'docker logout >/dev/null 2>&1 || true; rm -rf "$DOCKER_CONFIG"' EXIT

                        printf '%s' "$DOCKER_TOKEN" | \
                            docker login \
                                -u "$DOCKER_USER" \
                                --password-stdin

                        docker push "$DOCKER_NAMESPACE/urban-mobility-etl:$IMAGE_TAG"

                        docker push "$DOCKER_NAMESPACE/urban-mobility-backend:$IMAGE_TAG"

                        docker push "$DOCKER_NAMESPACE/urban-mobility-frontend:$IMAGE_TAG"
                    '''
                }
            }
        }

        stage('Verify Published Images') {
            steps {
                sh '''
                    for component in etl backend frontend
                    do
                        image="$DOCKER_NAMESPACE/urban-mobility-$component:$IMAGE_TAG"

                        docker manifest inspect "$image" > /dev/null

                        echo "Verified: $image"
                    done
                '''
            }
        }
    }

    post {
        always {
            junit(
                testResults: 'test-results.xml',
                allowEmptyResults: true
            )

            archiveArtifacts(
                artifacts: 'coverage.xml,test-results.xml',
                allowEmptyArchive: true
            )
        }

        success {
            echo "CI and Docker Hub publication successful: ${env.IMAGE_TAG}"
        }

        failure {
            echo 'Pipeline blocked: check the failed stage.'
        }
    }
}
