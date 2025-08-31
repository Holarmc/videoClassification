# Video Scene Interpretation Automation System

This project is a video analysis and organization system that uses AI to interpret video scenes, categorize them, and organize them into a structured folder hierarchy. It leverages Google Cloud's Video Intelligence API for in-depth analysis and a CrewAI-based system for intelligent categorization and summarization.

## Project Architecture

The system is composed of two main services:

1.  **Analysis Services (`analysis_services`):** This service is responsible for the core video processing and analysis. It includes:
    *   A Redis-based job queue to receive video processing requests.
    *   A worker that processes videos from the queue.
    *   Integration with Google Cloud's Video Intelligence API to analyze video content, including label detection, shot change detection, and object tracking.
    *   A file organization system that categorizes and stores processed videos based on their content.

2.  **CrewAI Services (`crewai_services`):** This service provides the AI-powered decision-making for the system. It uses a multi-agent system built with CrewAI to:
    *   Classify video scenes based on the analysis data.
    *   Summarize the content of the video.
    *   Provide enriched data for video organization.

The two services communicate with each other, with the `analysis_services` worker calling the `crewai_services` to get the final categorization and summary of the video.

## Getting Started

### Prerequisites

*   Python 3.10 or higher
*   Google Cloud SDK
*   Redis

### Setup

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-username/video-scene-interpretation-automation-system.git
    cd video-scene-interpretation-automation-system
    ```

2.  **Set up Google Cloud:**
    *   Create a Google Cloud project and enable the Video Intelligence API.
    *   Create a service account with the necessary permissions and download the JSON credentials file.
    *   Set the `GOOGLE_APPLICATION_CREDENTIALS` environment variable to the path of your credentials file.
    *   Set the `GOOGLE_CLOUD_PROJECT` environment variable to your Google Cloud project ID.
    *   Create a Google Cloud Storage bucket for processed videos and set the `GCS_BUCKET_NAME` environment variable.

3.  **Set up Redis:**
    *   Install and run Redis.
    *   Set the `REDIS_URL` environment variable to your Redis server's URL.

4.  **Install dependencies:**

    *   **Analysis Services:**
        ```bash
        cd analysis_services
        pip install -r requirements.txt
        ```

    *   **CrewAI Services:**
        ```bash
        cd ../crewai_services
        pip install -e .
        ```

### Running the System

1.  **Start the Analysis Services worker:**
    ```bash
    cd analysis_services
    python src/workers/main.py
    ```

2.  **Add a video to the queue:**
    You can add a video to the processing queue by publishing a job to the `video-jobs` Redis channel. The job should be a JSON object with the following structure:
    ```json
    {
      "gcsUri": "gs://your-bucket-name/your-video.mp4",
      "jobId": "your-job-id"
    }
    ```

## Folder Structure

The project is organized into two main folders: `analysis_services` and `crewai_services`.

### `analysis_services`

*   `notebooks/`: Jupyter notebooks for research and experimentation.
*   `scripts/`: Shell scripts for automating tasks.
*   `src/`: Source code for the analysis service.
    *   `data/`: Scripts for data processing.
    *   `features/`: Scripts for feature engineering.
    *   `models/`: Scripts for training and using models.
    *   `visualization/`: Scripts for data visualization.
    *   `workers/`: The main worker for processing videos.
*   `tests/`: Unit tests for the analysis service.

### `crewai_services`

*   `src/`: Source code for the CrewAI service.
    *   `video_scene_interpretation_automation_system/`: The main package for the CrewAI system.
        *   `config/`: Configuration files for the agents and tasks.
        *   `tools/`: Custom tools for the CrewAI agents.
        *   `crew.py`: The main CrewAI crew definition.
*   `knowledge/`: Knowledge base for the CrewAI agents.

## Usage

1.  Upload a video to your Google Cloud Storage bucket.
2.  Add a job to the `video-jobs` Redis queue with the GCS URI of the video.
3.  The worker will process the video, analyze it with the Video Intelligence API, and then use the CrewAI service to categorize and summarize it.
4.  The processed video will be organized into a structured folder hierarchy in the `processed_videos` directory.
5.  A zip file of the organized videos will be created and uploaded to your GCS bucket, and a signed download URL will be provided.

## Contributing

Contributions are welcome! Please feel free to submit a pull request or open an issue for any bugs or feature requests.

## License

This project is licensed under the MIT License.
