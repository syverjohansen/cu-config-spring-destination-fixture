package com.example.orders;

// Synthetic, test-only Spring Batch job. The source and destination tables come from
// src/main/resources/application.yml (pipeline.source.table, pipeline.destination.table).
// Supplying a different application.yml changes only the tables the SQL names.

import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.DataClassRowMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class OrdersCleanJobConfiguration {

    @Value("${pipeline.source.table}")
    private String sourceTable;

    @Value("${pipeline.destination.table}")
    private String destinationTable;

    @Bean
    public Step checkSource(JobRepository jobRepository, PlatformTransactionManager transactionManager,
            JdbcTemplate jdbcTemplate) {
        return new StepBuilder("checkSource", jobRepository)
            .tasklet((contribution, chunkContext) -> {
                jdbcTemplate.queryForObject("SELECT COUNT(*) FROM " + sourceTable, Long.class);
                return RepeatStatus.FINISHED;
            }, transactionManager)
            .build();
    }

    @Bean
    public JdbcCursorItemReader<Order> ordersReader(DataSource dataSource) {
        return new JdbcCursorItemReaderBuilder<Order>()
            .name("ordersReader")
            .dataSource(dataSource)
            .sql("SELECT order_id, customer_id, amount FROM " + sourceTable + " WHERE amount IS NOT NULL")
            .rowMapper(new DataClassRowMapper<>(Order.class))
            .build();
    }

    @Bean
    public JdbcBatchItemWriter<Order> ordersCleanWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Order>()
            .dataSource(dataSource)
            .sql("INSERT INTO " + destinationTable + " (order_id, customer_id, amount) VALUES (:orderId, :customerId, :amount)")
            .beanMapped()
            .build();
    }

    @Bean
    public Step loadOrdersClean(JobRepository jobRepository, PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<Order> ordersReader, JdbcBatchItemWriter<Order> ordersCleanWriter) {
        return new StepBuilder("loadOrdersClean", jobRepository)
            .<Order, Order>chunk(100, transactionManager)
            .reader(ordersReader)
            .writer(ordersCleanWriter)
            .build();
    }

    @Bean
    public Step verifyDestination(JobRepository jobRepository, PlatformTransactionManager transactionManager,
            JdbcTemplate jdbcTemplate) {
        return new StepBuilder("verifyDestination", jobRepository)
            .tasklet((contribution, chunkContext) -> {
                jdbcTemplate.queryForObject("SELECT COUNT(*) FROM " + destinationTable, Long.class);
                return RepeatStatus.FINISHED;
            }, transactionManager)
            .build();
    }

    @Bean
    public Job ordersCleanJob(JobRepository jobRepository, Step checkSource, Step loadOrdersClean,
            Step verifyDestination) {
        return new JobBuilder("ordersCleanJob", jobRepository)
            .start(checkSource)
            .next(loadOrdersClean)
            .next(verifyDestination)
            .build();
    }
}
