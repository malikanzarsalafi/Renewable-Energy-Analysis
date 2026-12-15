-- MySQL dump 10.13  Distrib 8.4.13, for Linux (x86_64)
--
-- Host: localhost    Database: renewable_energy_db
-- ------------------------------------------------------
-- Server version	8.4.13

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `countries`
--

DROP TABLE IF EXISTS `countries`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `countries` (
  `country_name` varchar(100) NOT NULL,
  PRIMARY KEY (`country_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `data_sources`
--

DROP TABLE IF EXISTS `data_sources`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `data_sources` (
  `source_id` int NOT NULL AUTO_INCREMENT,
  `source_name` varchar(255) NOT NULL,
  `website_url` varchar(500) DEFAULT NULL,
  `collected_by` varchar(100) DEFAULT NULL,
  PRIMARY KEY (`source_id`)
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `electricity_consumption`
--

DROP TABLE IF EXISTS `electricity_consumption`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `electricity_consumption` (
  `consumption_id` int NOT NULL AUTO_INCREMENT,
  `country_name` varchar(100) NOT NULL,
  `date` date NOT NULL,
  `electricity_consumption_mwh` decimal(20,4) DEFAULT NULL,
  `demand_mw` decimal(18,4) DEFAULT NULL,
  `imports_mwh` decimal(20,4) DEFAULT NULL,
  `exports_mwh` decimal(20,4) DEFAULT NULL,
  `source_id` int NOT NULL,
  `source_url` text,
  PRIMARY KEY (`consumption_id`),
  KEY `country_name` (`country_name`),
  KEY `source_id` (`source_id`),
  CONSTRAINT `electricity_consumption_ibfk_1` FOREIGN KEY (`country_name`) REFERENCES `countries` (`country_name`),
  CONSTRAINT `electricity_consumption_ibfk_2` FOREIGN KEY (`source_id`) REFERENCES `data_sources` (`source_id`)
) ENGINE=InnoDB AUTO_INCREMENT=2215 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `electricity_prices`
--

DROP TABLE IF EXISTS `electricity_prices`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `electricity_prices` (
  `price_id` int NOT NULL AUTO_INCREMENT,
  `country_name` varchar(100) NOT NULL,
  `date` date NOT NULL,
  `electricity_price` decimal(15,4) DEFAULT NULL,
  `currency` varchar(10) DEFAULT NULL,
  `price_unit` varchar(30) DEFAULT NULL,
  `market_information` text,
  `source_id` int NOT NULL,
  `source_url` text,
  `fuel_cost` decimal(15,4) DEFAULT NULL,
  `carbon_cost` decimal(15,4) DEFAULT NULL,
  PRIMARY KEY (`price_id`),
  KEY `country_name` (`country_name`),
  KEY `source_id` (`source_id`),
  CONSTRAINT `electricity_prices_ibfk_1` FOREIGN KEY (`country_name`) REFERENCES `countries` (`country_name`),
  CONSTRAINT `electricity_prices_ibfk_2` FOREIGN KEY (`source_id`) REFERENCES `data_sources` (`source_id`)
) ENGINE=InnoDB AUTO_INCREMENT=748 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `energy_generation`
--

DROP TABLE IF EXISTS `energy_generation`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `energy_generation` (
  `generation_id` int NOT NULL AUTO_INCREMENT,
  `country_name` varchar(100) NOT NULL,
  `year` int NOT NULL,
  `energy_type` varchar(100) NOT NULL,
  `installed_capacity_mw` decimal(18,4) DEFAULT NULL,
  `electricity_generation_mwh` decimal(20,4) DEFAULT NULL,
  `renewable_percentage` decimal(7,4) DEFAULT NULL,
  `source_id` int NOT NULL,
  `source_url` text,
  PRIMARY KEY (`generation_id`),
  KEY `country_name` (`country_name`),
  KEY `energy_type` (`energy_type`),
  KEY `source_id` (`source_id`),
  CONSTRAINT `energy_generation_ibfk_1` FOREIGN KEY (`country_name`) REFERENCES `countries` (`country_name`),
  CONSTRAINT `energy_generation_ibfk_2` FOREIGN KEY (`energy_type`) REFERENCES `energy_types` (`energy_type`),
  CONSTRAINT `energy_generation_ibfk_3` FOREIGN KEY (`source_id`) REFERENCES `data_sources` (`source_id`)
) ENGINE=InnoDB AUTO_INCREMENT=1431 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `energy_projects`
--

DROP TABLE IF EXISTS `energy_projects`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `energy_projects` (
  `project_id` int NOT NULL AUTO_INCREMENT,
  `project_name` varchar(255) NOT NULL,
  `country_name` varchar(100) NOT NULL,
  `capacity_mw` decimal(15,4) DEFAULT NULL,
  `energy_type` varchar(100) NOT NULL,
  `project_status` varchar(100) DEFAULT NULL,
  `source_id` int NOT NULL,
  `source_url` text,
  PRIMARY KEY (`project_id`),
  KEY `country_name` (`country_name`),
  KEY `energy_type` (`energy_type`),
  KEY `source_id` (`source_id`),
  CONSTRAINT `energy_projects_ibfk_1` FOREIGN KEY (`country_name`) REFERENCES `countries` (`country_name`),
  CONSTRAINT `energy_projects_ibfk_2` FOREIGN KEY (`energy_type`) REFERENCES `energy_types` (`energy_type`),
  CONSTRAINT `energy_projects_ibfk_3` FOREIGN KEY (`source_id`) REFERENCES `data_sources` (`source_id`)
) ENGINE=InnoDB AUTO_INCREMENT=328 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `energy_types`
--

DROP TABLE IF EXISTS `energy_types`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `energy_types` (
  `energy_type` varchar(100) NOT NULL,
  PRIMARY KEY (`energy_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `media`
--

DROP TABLE IF EXISTS `media`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `media` (
  `media_id` int NOT NULL AUTO_INCREMENT,
  `project_id` int DEFAULT NULL,
  `price_id` int DEFAULT NULL,
  `generation_id` int DEFAULT NULL,
  `consumption_id` int DEFAULT NULL,
  `media_type` varchar(30) NOT NULL,
  `file_name` varchar(255) NOT NULL,
  `original_url` text,
  `hdfs_path` text NOT NULL,
  PRIMARY KEY (`media_id`),
  KEY `project_id` (`project_id`),
  KEY `price_id` (`price_id`),
  KEY `generation_id` (`generation_id`),
  KEY `consumption_id` (`consumption_id`),
  CONSTRAINT `media_ibfk_1` FOREIGN KEY (`project_id`) REFERENCES `energy_projects` (`project_id`),
  CONSTRAINT `media_ibfk_2` FOREIGN KEY (`price_id`) REFERENCES `electricity_prices` (`price_id`),
  CONSTRAINT `media_ibfk_3` FOREIGN KEY (`generation_id`) REFERENCES `energy_generation` (`generation_id`),
  CONSTRAINT `media_ibfk_4` FOREIGN KEY (`consumption_id`) REFERENCES `electricity_consumption` (`consumption_id`),
  CONSTRAINT `media_chk_1` CHECK ((((((`project_id` is not null) + (`price_id` is not null)) + (`generation_id` is not null)) + (`consumption_id` is not null)) = 1))
) ENGINE=InnoDB AUTO_INCREMENT=82 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `monthly_electricity_generation`
--

DROP TABLE IF EXISTS `monthly_electricity_generation`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `monthly_electricity_generation` (
  `generation_id` int NOT NULL AUTO_INCREMENT,
  `country_name` varchar(100) NOT NULL,
  `date` date NOT NULL,
  `total_generation_mwh` decimal(20,4) DEFAULT NULL,
  `observation_flag` varchar(100) DEFAULT NULL,
  `source_id` int NOT NULL,
  `source_url` text,
  PRIMARY KEY (`generation_id`),
  UNIQUE KEY `country_name` (`country_name`,`date`,`source_id`),
  KEY `source_id` (`source_id`),
  CONSTRAINT `monthly_electricity_generation_ibfk_1` FOREIGN KEY (`country_name`) REFERENCES `countries` (`country_name`),
  CONSTRAINT `monthly_electricity_generation_ibfk_2` FOREIGN KEY (`source_id`) REFERENCES `data_sources` (`source_id`)
) ENGINE=InnoDB AUTO_INCREMENT=2215 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-15 22:27:03
