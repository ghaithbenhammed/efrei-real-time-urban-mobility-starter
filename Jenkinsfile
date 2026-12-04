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
        IMAGE_NAME = 'urban-mobility-etl'
    }

    triggers {
        pollSCM('H/2 * * * *')
    }

    stages {

        stage('Checkout GitHub') {
            steps {
                git branch: 'dev',
                    url: 'https://github.com/ghaithbenhammed/efrei-real-time-urban-mobility-starter.git'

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
                script {
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short HEAD',
                        returnStdout: true
                    ).trim()
                }

                sh '''
                    docker build \
                        -t "$IMAGE_NAME:$IMAGE_TAG" \
                        .
                '''
            }
        }

        stage('Verify Image') {
            steps {
                sh '''
                    docker image inspect \
                        "$IMAGE_NAME:$IMAGE_TAG"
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
            echo 'CI pipeline completed successfully.'
        }

        failure {
            echo 'CI pipeline blocked: check the failed stage.'
        }
    }
}
