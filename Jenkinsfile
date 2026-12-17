// Team Syntax Error - CI pipeline
// Runs on every new commit to main: install, lint, unit tests, then posts the result to Webex.
pipeline {
    agent any

    triggers {
        // Jenkins runs on a local VM that GitHub cannot reach, so it polls GitHub every minute.
        pollSCM('* * * * *')
    }

    options {
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    environment {
        // Loaded from Jenkins Credentials at build time and masked in the log.
        WEBEX_BOT_TOKEN = credentials('webex-bot-token')
        WEBEX_ROOM_ID   = credentials('webex-room-id')
    }

    stages {
        stage('Install') {
            steps {
                sh '''
                    python3 -m venv venv
                    . venv/bin/activate
                    pip install --quiet --upgrade pip
                    pip install --quiet -r requirements.txt
                '''
            }
        }
        stage('Lint') {
            steps {
                sh '. venv/bin/activate && flake8'
            }
        }
        stage('Unit Tests') {
            steps {
                sh '''
                    mkdir -p reports
                    . venv/bin/activate
                    pytest -v --junitxml=reports/junit.xml
                '''
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'reports/junit.xml'
        }
        success {
            sh '. venv/bin/activate && python -m app.notify SUCCESS'
        }
        failure {
            sh '[ -d venv ] && . venv/bin/activate; python3 -m app.notify FAILURE || true'
        }
    }
}
